"""Runtime settings resolved from CLI options and environment variables."""

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_BASE_URL = "http://testfarm-ncy.pdgm.com"
DEFAULT_BRANCH = "trunk"
DEFAULT_DAYS = 14
DEFAULT_REQUEST_DELAY = 0.5
DEFAULT_CACHE_TTL = 6 * 3600
FLAKY_THRESHOLD = 7.0


@dataclass
class Settings:
    base_url: str = field(
        default_factory=lambda: os.environ.get("TF_BASE_URL", DEFAULT_BASE_URL).rstrip("/"))
    profile_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("TF_PROFILE_DIR", "chrome_profile")))
    output_dir: Path = field(default_factory=lambda: Path(os.environ.get("TF_OUTPUT", "output")))
    branch: str = DEFAULT_BRANCH
    days: int = DEFAULT_DAYS
    request_delay: float = DEFAULT_REQUEST_DELAY
    cache_ttl: int = DEFAULT_CACHE_TTL
    refresh: bool = False
    headed: bool = False
    credentials_id: str | None = None

    @property
    def cache_dir(self) -> Path:
        return self.output_dir / ".cache" / "tf_agent"

    def credentials(self) -> tuple[str | None, str | None]:
        """TF_USERNAME/TF_PASSWORD, else <credentials_id>_USR/_PSW."""
        user = os.environ.get("TF_USERNAME")
        password = os.environ.get("TF_PASSWORD")
        if self.credentials_id:
            user = user or os.environ.get(f"{self.credentials_id}_USR")
            password = password or os.environ.get(f"{self.credentials_id}_PSW")
        return user, password
