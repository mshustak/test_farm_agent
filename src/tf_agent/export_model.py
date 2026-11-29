"""Normalized, flat records for scheduled reporting exports."""

from datetime import datetime
from typing import Any

from .parsing import elapsed_seconds, normalize_timestamp

SCHEMA_VERSION = "1"


def _failure_reason(status: object, failed_step: object) -> str | None:
    if str(status or "").lower() not in {"failed", "error"}:
        return None
    code = str(failed_step or "").upper()
    return {"C": "Crash", "V": "Verify", "R": "Run", "I": "Squish",
            "T": "Timeout", "O": "Other", "X": "Other"}.get(code[:1], "Other")


def normalize_runs(rows: list[dict[str, Any]], observed_at: str | None = None
                   ) -> list[dict[str, Any]]:
    """Convert TestFarm rows into stable Power BI run records."""
    observed = normalize_timestamp(observed_at) or datetime.now().astimezone().isoformat(timespec="seconds")
    out = []
    for row in rows:
        start = normalize_timestamp(row.get("start_time"))
        end = normalize_timestamp(row.get("end_time"))
        duration = row.get("elapsed_seconds")
        if duration in (None, ""):
            duration = elapsed_seconds(start, end)
        try:
            duration = int(duration) if duration is not None else None
        except (TypeError, ValueError):
            duration = None
        out.append({
            "task_id": row.get("task_id"),
            "run_id": str(row.get("run_id") or ""),
            "test_name": row.get("test_name"),
            "test_path": row.get("test_path"),
            "groups": ",".join(row.get("groups") or []),
            "branch": row.get("branch"),
            "site": row.get("site"),
            "platform": row.get("platform"),
            "node": row.get("node"),
            "status": row.get("status"),
            "failed_step": row.get("failed_step"),
            "failure_reason": _failure_reason(row.get("status"), row.get("failed_step")),
            "start_time": start,
            "end_time": end,
            "elapsed_seconds": duration,
            "observed_at": observed,
            "source_url": row.get("source_url"),
            "schema_version": SCHEMA_VERSION,
        })
    return out
