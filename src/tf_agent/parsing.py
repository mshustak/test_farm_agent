"""Pure HTML/JSON parsing helpers for TestFarm pages (no network)."""

import html as html_lib
import re
from datetime import datetime

# Build line: "(id: HEAD|62440|c48f0689786|20260624-1635)"
BUILD_ID_RE = re.compile(r"\(id:\s*([^|]+)\|(\d+)\|([0-9a-fA-F]+)\|([0-9-]+)\)")
START_TIME_RE = re.compile(r"Start Time\s*</th>\s*<td[^>]*>\s*([^<]+)", re.IGNORECASE)
END_TIME_RE = re.compile(
    r"(?:End Time|Finish Time|Completion Time|Stop Time)\s*</th>\s*<td[^>]*>\s*([^<]+)",
    re.IGNORECASE,
)
HISTORY_CELL_RE = re.compile(
    r'<td>(\d{4}-\d{2}-\d{2})</td>'
    r'|class="(Passed|Failed|Error|Running|[A-Za-z ]*?)"\s+id="testHistory"'
    r'[^>]*?rel="(\d+)"[^>]*?node-tag="([^"]+)"'
)
# Same widget with a different attribute order (per-task status-history page).
CELL_FALLBACK_RE = re.compile(
    r'<td[^>]*class="(?P<status>Passed|Failed|Error|Running|[A-Za-z ]*?)"[^>]*'
    r'rel="(?P<run>\d+)"[^>]*node-tag="(?P<node>[^"]*)"', re.IGNORECASE)
DATE_CELL_RE = re.compile(r"<td>(\d{4}-\d{2}-\d{2})</td>")
FLAKINESS_RE = re.compile(
    r'flakiness \(blinking\) score">Flakiness&nbsp;([\d.]+)\s*/\s*10', re.IGNORECASE)
STATUS_CODE_RE = re.compile(r'>\s*([CVRITOX])(\d{1,4})\s*<')
STATUS_CODE_PAREN_RE = re.compile(r'\(\s*([CVRITOX])(\d{1,4})\s*\)', re.IGNORECASE)
T_ID_RE = re.compile(r"t_id=(\d+)")
TEST_ID_RE = re.compile(r"test_id=(\d+)")
HISTORY_DIV_RE = re.compile(
    r'<div\b[^>]*\bid=["\']history_div["\'][^>]*\brel=["\'](\d+)["\']', re.IGNORECASE)
TEST_NAME_RE = re.compile(r"(?is)<title>\s*(.*?)\s*</title>")
NO_LOG_RE = re.compile(r"no log available", re.IGNORECASE)
CTRL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
LOGIN_PAGE_RE = re.compile(r'id="testfarmLogin"|<input[^>]*id="password"', re.IGNORECASE)

# Status code "<letter><step>", e.g. V93 = Verify failure at step 93; O/X have no specific meaning.
REASON_BY_LETTER = {"C": "Crash", "V": "Verify", "R": "Run", "I": "Squish", "T": "Timeout",
                    "O": "Other", "X": "Other"}
REASON_RANK = {"Crash": 0, "Timeout": 0, "Verify": 1, "Run": 2, "Squish": 3, "Other": 4}
FINAL_STATUSES = {"passed", "failed", "error"}
FAILED_STATUSES = {"failed", "error"}


def is_failure(status: str | None) -> bool:
    return (status or "").strip().lower() in FAILED_STATUSES


def failure_reason(code: str | None) -> str:
    return REASON_BY_LETTER.get((code or "").strip().upper()[:1], "Other")


def parse_step_number(code: str | None) -> int | None:
    m = re.match(r"\s*[A-Za-z]\s*(\d+)", code or "")
    return int(m.group(1)) if m else None


def looks_like_login_page(text: str | None) -> bool:
    return bool(LOGIN_PAGE_RE.search(text or ""))


def log_html_to_text(raw: str | None, max_chars: int = 0) -> str:
    if not raw:
        return ""
    text = re.sub(r"(?i)<br\s*/?>", "\n", raw)
    text = re.sub(r"<[^>]+>", "", text)
    text = html_lib.unescape(text)
    text = CTRL_CHAR_RE.sub("", text)
    text = "\n".join(line.rstrip() for line in text.split("\n")).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    if max_chars and len(text) > max_chars:
        text = text[:max_chars].rstrip() + "\n...[truncated]"
    return text


def parse_history_cells(html: str | None) -> list[dict[str, str]]:
    """Return ``[{date, run_id, status, node}]`` in document order."""
    html = html or ""
    cells: list[dict[str, str]] = []
    current_date = ""
    for m in HISTORY_CELL_RE.finditer(html):
        if m.group(1):
            current_date = m.group(1)
            continue
        cells.append({"date": current_date, "run_id": m.group(3),
                      "status": (m.group(2) or "").strip(), "node": m.group(4) or ""})
    if cells:
        return cells

    marks = [(m.start(), "date", m) for m in DATE_CELL_RE.finditer(html)]
    marks += [(m.start(), "cell", m) for m in CELL_FALLBACK_RE.finditer(html)]
    for _pos, kind, m in sorted(marks, key=lambda item: item[0]):
        if kind == "date":
            current_date = m.group(1)
        else:
            cells.append({"date": current_date, "run_id": m.group("run"),
                          "status": (m.group("status") or "").strip(),
                          "node": m.group("node") or ""})
    return cells


def normalize_cells(cells: list[dict[str, str]], platform: str | None = None,
                    since: str | None = None) -> list[dict[str, str]]:
    """Keep final verdicts only, filter by node/date, dedupe, sort oldest first."""
    out, seen = [], set()
    for cell in cells:
        if (cell.get("status") or "").strip().lower() not in FINAL_STATUSES:
            continue
        if platform and platform.lower() not in (cell.get("node") or "").lower():
            continue
        if since and (cell.get("date") or "") < since:
            continue
        key = (cell.get("run_id"), cell.get("node"))
        if key in seen:
            continue
        seen.add(key)
        out.append(cell)
    out.sort(key=lambda c: (c.get("date") or "", int(c.get("run_id") or 0)))
    return out


def parse_flakiness(html: str | None) -> float | None:
    m = FLAKINESS_RE.search(html or "")
    return float(m.group(1)) if m else None


def parse_status_code(html: str | None) -> str | None:
    m = STATUS_CODE_RE.search(html or "") or STATUS_CODE_PAREN_RE.search(html or "")
    return f"{m.group(1).upper()}{m.group(2)}" if m else None


def parse_build(html: str | None) -> dict | None:
    m = BUILD_ID_RE.search(html or "")
    if not m:
        return None
    return {"ref": m.group(1).strip(), "count": int(m.group(2)),
            "sha": m.group(3).strip(), "when": m.group(4).strip()}


def parse_start_time(html: str | None) -> str | None:
    m = START_TIME_RE.search(html or "")
    return m.group(1).strip() if m else None


def parse_end_time(html: str | None) -> str | None:
    m = END_TIME_RE.search(html or "")
    return m.group(1).strip() if m else None


def normalize_timestamp(value: object) -> str | None:
    """Return a stable ISO timestamp, preserving timezone when supplied."""
    text = str(value or "").strip()
    if not text:
        return None
    candidates = (text, text.replace("/", "-"))
    for candidate in candidates:
        try:
            parsed = datetime.fromisoformat(candidate.replace("Z", "+00:00"))
        except ValueError:
            continue
        return parsed.isoformat(timespec="seconds")
    return text


def elapsed_seconds(start: object, end: object) -> int | None:
    """Calculate duration only when both timestamps parse successfully."""
    start_text = normalize_timestamp(start)
    end_text = normalize_timestamp(end)
    if not start_text or not end_text:
        return None
    try:
        seconds = int((datetime.fromisoformat(end_text) - datetime.fromisoformat(start_text)).total_seconds())
    except ValueError:
        return None
    return seconds if seconds >= 0 else None


def parse_task_page(html: str | None) -> dict[str, str | None]:
    """Latest run identity from ``/testrun/?task_id=...``."""
    html = html or ""
    run = T_ID_RE.search(html)
    test = TEST_ID_RE.search(html) or HISTORY_DIV_RE.search(html)
    name = TEST_NAME_RE.search(html)
    return {"run_id": run.group(1) if run else None,
            "test_id": test.group(1) if test else None,
            "test_name": html_lib.unescape(name.group(1).strip()) if name else None}


def extract_div_by_id(html: str | None, div_id: str) -> str:
    """Inner HTML of ``<div id="div_id">`` (depth-balanced)."""
    html = html or ""
    m = re.search(rf'<div\s+id="{re.escape(div_id)}"[^>]*>', html)
    if not m:
        return ""
    start, depth = m.end(), 1
    for mm in re.finditer(r"<div\b|</div>", html[start:]):
        depth += 1 if mm.group(0) == "<div" else -1
        if depth == 0:
            return html[start:start + mm.start()]
    return html[start:]


def looks_like_crash(html: str | None) -> bool:
    if not html:
        return False
    return ("Crash File" in html
            or bool(extract_div_by_id(html, "CrashInfo").strip())
            or bool(extract_div_by_id(html, "fullCrashInfo").strip()))


def _props_rows(div_html: str) -> list[tuple[str, str]]:
    rows = []
    for row in re.finditer(r"<tr\b[^>]*>(.*?)</tr>", div_html or "", re.S):
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", row.group(1), re.S)
        if len(cells) < 2:
            continue
        key, val = log_html_to_text(cells[0]).strip(), log_html_to_text(cells[1]).strip()
        if key or val:
            rows.append((key, val))
    return rows


def windows_crash_stack(html: str | None) -> str:
    """Crash info rendered in the run page (``[More...]`` box on Windows)."""
    full = extract_div_by_id(html, "fullCrashInfo")
    partial = extract_div_by_id(html, "CrashInfo")
    src = full if full.strip() else partial
    if not src.strip():
        return ""
    lines = []
    for k, v in _props_rows(partial):
        if k.lower().startswith("crash file") and v:
            lines.append(f"Crash File: {v}")
            break
    for k, v in _props_rows(src):
        if k.lower().startswith("crash file"):
            continue
        if "\n" in v:
            if k:
                lines.append(f"{k}:")
            lines.extend("  " + ln for ln in v.splitlines() if ln.strip())
        elif k:
            lines.append(f"{k}: {v}")
        elif v:
            lines.append(v)
    return "\n".join(lines).strip()


def failing_step_title(steps: list[dict], step_no: int) -> str:
    """Title of the failing step plus the ERROR/FATAL steps that follow it."""
    by_order = {s.get("order"): s for s in steps if s.get("order") is not None}
    step = by_order.get(step_no)
    if step is None:
        return f"(step {step_no} not found)"
    parts = [(step.get("step_name") or "").strip()]
    nxt = step_no + 1
    while nxt in by_order and str(by_order[nxt].get("type", "")).upper() in {"ERROR", "FATAL"}:
        parts.append((by_order[nxt].get("step_name") or "").strip())
        nxt += 1
    return "\n".join(p for p in parts if p)


def last_stop_step(steps: list[dict]) -> dict | None:
    stop = None
    for s in steps:
        if str(s.get("type", "")).strip().lower() == "stop":
            stop = s
    if stop is None and steps:
        stop = max(steps, key=lambda s: s.get("order") or 0)
    return stop
