"""Authenticated, throttled, cached TestFarm HTTP client (Playwright session)."""

import getpass
import hashlib
import json
import time
from datetime import datetime
from urllib.parse import quote, urlencode

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

from .config import Settings
from .parsing import looks_like_login_page

NAV_TIMEOUT = 60_000
API_TIMEOUT = 300_000
LOGIN_WAIT_TIMEOUT = 300_000


class NotAuthenticated(RuntimeError):
    pass


class TestFarmClient:
    """Use as a context manager: ``with TestFarmClient(settings) as tf: ...``."""

    def __init__(self, settings: Settings):
        self.s = settings
        self._pw = None
        self._ctx = None
        self._page = None
        self._last_request = 0.0

    # -- URLs ------------------------------------------------------------ #
    def task_url(self, task_id: str) -> str:
        return f"{self.s.base_url}/testrun/?task_id={quote(task_id)}"

    def run_url(self, run_id: str) -> str:
        return f"{self.s.base_url}/testrun/?t_id={quote(str(run_id))}"

    def status_history_url(self, task_id: str) -> str:
        return (f"{self.s.base_url}/api/get_status_history/{quote(task_id)}"
                f"?pbranch={quote(self.s.branch)}&dp={int(self.s.days)}")

    def timeline_url(self, run_id: str, test_id: str, bdate: str, edate: str) -> str:
        params = {"t_id": run_id, "test_id": test_id, "eng": "testlab", "dp": self.s.days,
                  "step_id": "", "bdate": bdate, "edate": edate}
        return f"{self.s.base_url}/api/history?{urlencode(params)}"

    def steps_url(self, run_id: str) -> str:
        return f"{self.s.base_url}/api/steps?t_id={quote(str(run_id))}&full=true"

    def step_log_url(self, run_id: str, step_id, order) -> str:
        return f"{self.s.base_url}/api/log/step?" + urlencode(
            {"st_id": step_id, "order": order, "t_id": run_id})

    def testruns_history_url(self, from_date: str, to_date: str, jplatform: str,
                             site: str, status: str = "Any") -> str:
        params = [("from_date", from_date), ("to_date", to_date), ("site", site),
                  ("status", status), ("flag", "Any"), ("view_exec_mode", "Any"),
                  ("sc_status", "Any"), ("jf", ""), ("pbranch", self.s.branch),
                  ("jplatform", jplatform), ("jf_mode", ""), ("failed_nbdays", "%"),
                  ("tests_list", "Any")]
        return f"{self.s.base_url}/api/testruns_history?" + urlencode(params, quote_via=quote)

    # -- session --------------------------------------------------------- #
    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *_exc):
        self.close()

    def _launch(self, headless: bool):
        self.s.profile_dir.mkdir(parents=True, exist_ok=True)
        self._pw = sync_playwright().start()
        try:
            self._ctx = self._pw.chromium.launch_persistent_context(
                str(self.s.profile_dir), headless=headless)
        except Exception:
            self._pw.stop()
            self._pw = None
            raise
        self._page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()
        self._page.set_default_timeout(NAV_TIMEOUT)

    def open(self):
        self._launch(headless=not self.s.headed)
        self._ensure_logged_in()

    def close(self):
        ctx, pw = self._ctx, self._pw
        self._ctx = None
        self._pw = None
        if ctx is not None:
            try:
                ctx.close()
            except Exception:
                pass
        if pw is not None:
            try:
                pw.stop()
            except Exception:
                pass

    def _is_login_page(self) -> bool:
        return (self._page.query_selector("#testfarmLogin") is not None
                or self._page.query_selector("input#password") is not None)

    def _submit_credentials(self, user: str, password: str):
        self._page.fill("#username", user)
        self._page.fill("#password", password)
        self._page.click("#testfarmLogin button[type=submit]")
        try:
            self._page.wait_for_load_state("networkidle", timeout=NAV_TIMEOUT)
        except PWTimeout:
            pass

    def _ensure_logged_in(self):
        url = self.s.base_url + "/"
        self._page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        if not self._is_login_page():
            return
        user, password = self.s.credentials()
        if not (user and password):
            raise NotAuthenticated(
                "not authenticated to TestFarm; run `uv run tf-agent login` from an "
                "interactive terminal, or supply TF_USERNAME/TF_PASSWORD")
        self._submit_credentials(user, password)
        self._page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
        if self._is_login_page():
            raise NotAuthenticated("TestFarm login failed; check the supplied credentials")

    def login(self) -> str:
        """Log in (credentials or interactive) and persist the session in the profile."""
        user, password = self.s.credentials()
        self._launch(headless=not self.s.headed)
        try:
            self._page.goto(self.s.base_url + "/", wait_until="domcontentloaded",
                            timeout=NAV_TIMEOUT)
            if not self._is_login_page():
                return "Already logged in; the saved session is still valid."
            if self.s.headed and not (user and password):
                print("A browser window has opened. Please log in to TestFarm...")
                self._page.wait_for_function(
                    "() => !document.querySelector('#testfarmLogin')"
                    " && !document.querySelector('input#password')",
                    timeout=LOGIN_WAIT_TIMEOUT)
                return "Login detected; session saved to the browser profile."

            try:
                user = user or input("TestFarm username: ").strip()
                password = password or getpass.getpass("TestFarm password: ")
            except (EOFError, OSError) as exc:
                raise NotAuthenticated(
                    "interactive login requires a terminal; run `uv run tf-agent login` "
                    "from an interactive terminal") from exc
            if not user or not password:
                raise NotAuthenticated("TestFarm username and password are required")

            self._submit_credentials(user, password)
            self._page.goto(self.s.base_url + "/", wait_until="domcontentloaded",
                            timeout=NAV_TIMEOUT)
            if self._is_login_page():
                raise NotAuthenticated("TestFarm login failed; check the supplied credentials")
            return "Logged in; session saved to the browser profile."
        finally:
            self.close()

    # -- requests -------------------------------------------------------- #
    def _throttle(self):
        delay = max(0.0, self.s.request_delay)
        wait = delay - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.monotonic()

    def _cache_path(self, url: str):
        return self.s.cache_dir / (hashlib.sha1(url.encode("utf-8")).hexdigest() + ".json")

    def get_text(self, url: str, timeout: int = NAV_TIMEOUT, use_cache: bool = True) -> str:
        path = self._cache_path(url)
        if use_cache and not self.s.refresh and self.s.cache_ttl > 0 and path.is_file():
            try:
                blob = json.loads(path.read_text(encoding="utf-8"))
                if time.time() - float(blob.get("fetched_at_epoch", 0)) < self.s.cache_ttl:
                    return blob.get("text", "")
            except (OSError, ValueError):
                pass

        self._throttle()
        resp = self._ctx.request.get(url, timeout=timeout)
        if resp.status >= 400:
            raise RuntimeError(f"HTTP {resp.status} for {url}")
        text = resp.text()

        # Never cache a login redirect; it would mask a later valid session.
        if use_cache and self.s.cache_ttl > 0 and not looks_like_login_page(text):
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps({
                    "url": url,
                    "fetched_at": datetime.now().isoformat(timespec="seconds"),
                    "fetched_at_epoch": time.time(),
                    "text": text}), encoding="utf-8")
            except OSError:
                pass
        return text

    def get_json(self, url: str, timeout: int = NAV_TIMEOUT):
        return json.loads(self.get_text(url, timeout))
