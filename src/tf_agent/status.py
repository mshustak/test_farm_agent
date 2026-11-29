"""High-level queries: task status, run history, failure onset, run detail, groups."""

import difflib
import re
from datetime import datetime, timedelta
from typing import Any

from . import parsing as p
from .client import API_TIMEOUT, TestFarmClient
from .config import FLAKY_THRESHOLD
from .ids import TASK_RE, task_number, validate_task_id

# EPOSTESTS runs are reported by these sites; Nancy only hosts SKUATESTS.
EPOS_SITES = ["Israel", "Pau"]


def resolve_task(tf: TestFarmClient, task_id: str) -> dict[str, str | None]:
    """Most recent run of a task: ``{run_id, test_id, test_name}``."""
    return p.parse_task_page(tf.get_text(tf.task_url(task_id)))


def fetch_history(tf: TestFarmClient, task_id: str, platform: str | None = None
                  ) -> tuple[list[dict[str, str]], float | None, str]:
    """Return (cells oldest->newest, flakiness, source_url) over ``settings.days``."""
    url = tf.status_history_url(task_id)
    html = tf.get_text(url, API_TIMEOUT)
    cells = p.parse_history_cells(html)
    flakiness = p.parse_flakiness(html)

    if not cells:
        identity = resolve_task(tf, task_id)
        if identity.get("run_id") and identity.get("test_id"):
            today = datetime.today()
            url = tf.timeline_url(identity["run_id"], identity["test_id"],
                                  (today - timedelta(days=tf.s.days)).strftime("%Y-%m-%d"),
                                  today.strftime("%Y-%m-%d"))
            html = tf.get_text(url, API_TIMEOUT)
            cells = p.parse_history_cells(html)
            if flakiness is None:
                flakiness = p.parse_flakiness(html)

    since = (datetime.today() - timedelta(days=tf.s.days)).strftime("%Y-%m-%d")
    return p.normalize_cells(cells, platform, since), flakiness, url


def summarize(cells: list[dict[str, str]]) -> dict[str, Any]:
    failures = [c for c in cells if p.is_failure(c["status"])]
    flips, previous = 0, None
    for cell in cells:
        current = p.is_failure(cell["status"])
        if previous is not None and current != previous:
            flips += 1
        previous = current

    by_node: dict[str, dict[str, Any]] = {}
    for cell in cells:
        entry = by_node.setdefault(cell.get("node") or "?", {
            "runs": 0, "failures": 0, "first_failure": None, "last_failure": None})
        entry["runs"] += 1
        if p.is_failure(cell["status"]):
            entry["failures"] += 1
            entry["first_failure"] = entry["first_failure"] or cell["date"]
            entry["last_failure"] = cell["date"]

    return {
        "runs": len(cells),
        "passed": len(cells) - len(failures),
        "failed": len(failures),
        "flips": flips,
        "first_run_date": cells[0]["date"] if cells else None,
        "last_run_date": cells[-1]["date"] if cells else None,
        "first_failure": failures[0] if failures else None,
        "last_failure": failures[-1] if failures else None,
        "by_node": by_node,
    }


def failure_streaks(cells: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Consecutive failures per node; many 1-run streaks means blinking."""
    by_node: dict[str, list[dict[str, str]]] = {}
    for cell in cells:
        by_node.setdefault(cell.get("node") or "?", []).append(cell)

    streaks: list[dict[str, Any]] = []
    for node, node_cells in by_node.items():
        current: dict[str, Any] | None = None
        for cell in node_cells:
            if p.is_failure(cell["status"]):
                if current is None:
                    current = {"node": node, "start_date": cell["date"],
                               "end_date": cell["date"], "runs": 0, "run_ids": []}
                current["end_date"] = cell["date"]
                current["runs"] += 1
                current["run_ids"].append(cell["run_id"])
            elif current is not None:
                streaks.append(current)
                current = None
        if current is not None:
            current["ongoing"] = True
            streaks.append(current)
    streaks.sort(key=lambda s: (s["start_date"] or "", s["node"]))
    return streaks


def latest_by_node(cells: list[dict[str, str]]) -> list[dict[str, str]]:
    latest: dict[str, dict[str, str]] = {}
    for cell in cells:
        latest[cell.get("node") or "?"] = cell
    return [latest[k] for k in sorted(latest)]


def _step_log(tf: TestFarmClient, run_id: str, step: dict) -> str:
    if step.get("id") is None or step.get("order") is None:
        return ""
    return p.log_html_to_text(tf.get_text(tf.step_log_url(run_id, step["id"], step["order"])))


def fetch_run_detail(tf: TestFarmClient, run_id: str, platform: str = "",
                     want_log: bool = True) -> dict[str, Any]:
    """Status code, reason, build, failing step, error log and crash stack of one run."""
    url = tf.run_url(run_id)
    html = tf.get_text(url)
    code = p.parse_status_code(html)
    crash = p.looks_like_crash(html)
    detail: dict[str, Any] = {
        "run_id": run_id,
        "url": url,
        "failed_step": code,
        "reason": p.failure_reason(code) if code else ("Crash" if crash else None),
        "crash": crash,
        "build": p.parse_build(html),
        "start_time": p.parse_start_time(html),
        "failing_step": "",
        "error_details": "",
        "call_stack": "",
        "notes": [],
    }
    if not want_log:
        return detail

    try:
        steps = tf.get_json(tf.steps_url(run_id)).get("data", [])
    except Exception as exc:
        steps = []
        detail["notes"].append(f"steps unavailable: {exc}")

    step_no = p.parse_step_number(code)
    if step_no is not None and steps:
        detail["failing_step"] = p.failing_step_title(steps, step_no)
        step = next((s for s in steps if s.get("order") == step_no), None)
        if step:
            try:
                detail["error_details"] = _step_log(tf, run_id, step)
            except Exception as exc:
                detail["notes"].append(f"step log unavailable: {exc}")

    if crash:
        plat = platform.lower()
        stack = "" if "lin" in plat else p.windows_crash_stack(html)
        if not stack and "win" not in plat:
            stop = p.last_stop_step(steps)
            if stop:
                try:
                    log = _step_log(tf, run_id, stop)
                    stack = "" if p.NO_LOG_RE.search(log) else log
                except Exception as exc:
                    detail["notes"].append(f"call stack unavailable: {exc}")
        detail["call_stack"] = stack
    return detail


def classify_runs(tf: TestFarmClient, cells: list[dict[str, str]], limit: int
                  ) -> list[dict[str, Any]]:
    """Label the first *limit* failing runs with their reason (no logs)."""
    out = []
    for cell in [c for c in cells if p.is_failure(c["status"])][:limit]:
        try:
            d = fetch_run_detail(tf, cell["run_id"], cell.get("node", ""), want_log=False)
            out.append({**cell, "reason": d["reason"], "failed_step": d["failed_step"],
                        "crash": d["crash"], "build_sha": (d["build"] or {}).get("sha")})
        except Exception as exc:
            out.append({**cell, "reason": None, "failed_step": None, "error": str(exc)})
    return out


def get_status(tf: TestFarmClient, task_id: str, platform: str | None = None,
               with_details: bool = True) -> dict[str, Any]:
    """Aggregate current status of a task across its nodes."""
    identity = resolve_task(tf, task_id)
    cells, flakiness, source = fetch_history(tf, task_id, platform)
    latest = latest_by_node(cells)

    nodes = []
    for cell in latest:
        entry: dict[str, Any] = dict(cell)
        if with_details and p.is_failure(cell["status"]):
            try:
                entry["detail"] = fetch_run_detail(tf, cell["run_id"], cell.get("node", ""))
            except Exception as exc:
                entry["detail"] = {"run_id": cell["run_id"], "notes": [str(exc)]}
        nodes.append(entry)

    if not nodes:
        overall = "Unknown"
    elif any(p.is_failure(n["status"]) for n in nodes):
        overall = "Failed"
    else:
        overall = "Passed"

    return {
        "task_id": task_id,
        "test_name": identity.get("test_name"),
        "task_url": tf.task_url(task_id),
        "latest_run_id": identity.get("run_id"),
        "branch": tf.s.branch,
        "days": tf.s.days,
        "overall": overall,
        "flakiness": flakiness,
        "flaky": flakiness is not None and flakiness <= FLAKY_THRESHOLD,
        "nodes": nodes,
        "summary": summarize(cells),
        "source": source,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }


def normalize_group(value: Any) -> str:
    return str(value or "").strip().lstrip("@").strip().upper()


def row_groups(value: Any) -> dict[str, str]:
    """Normalized -> display name; ``tests_group`` may hold several tags (``@A,@B``)."""
    out = {}
    for tag in re.split(r"[,;\s]+", str(value or "")):
        if normalize_group(tag):
            out[normalize_group(tag)] = tag.strip().lstrip("@")
    return out


def _run_from_row(row: dict, site: str) -> dict[str, Any]:
    return {
        "status": row.get("status"),
        "run_id": str(row.get("id") or row.get("testrun_id") or ""),
        "failed_step": row.get("failed_step") or None,
        "start_time": row.get("start_time_nosec") or row.get("start_time"),
        "end_time": (row.get("end_time") or row.get("finish_time")
                     or row.get("completion_time") or row.get("stop_time")),
        "elapsed_seconds": row.get("elapsed_seconds") or row.get("duration_seconds"),
        "node": row.get("platform"),
        "site": site,
    }


def collect_export_rows(rows_by_site: dict[str, list[dict]],
                        platform: str | None = None) -> list[dict[str, Any]]:
    """Return every EPOSTESTS run row in a Power BI-friendly shape."""
    rows: list[dict[str, Any]] = []
    for site, source_rows in rows_by_site.items():
        for row in source_rows:
            raw_task = str(row.get("task_id") or "")
            if not TASK_RE.match(raw_task):
                continue
            jira_platform = (row.get("jira_platform")
                             or row.get("platform_generic_name") or "?").strip()
            if platform and platform.lower() not in jira_platform.lower():
                continue
            task_id = validate_task_id(raw_task)
            run = _run_from_row(row, site)
            if not run["run_id"]:
                continue
            rows.append({
                "task_id": task_id,
                "test_name": row.get("name") or row.get("test_name"),
                "test_path": row.get("test_path") or row.get("path"),
                "groups": sorted(row_groups(row.get("tests_group")).values()),
                "branch": row.get("product_branch"),
                "platform": jira_platform,
                **run,
            })
    return rows


def _similar_groups(want: str, seen: dict[str, str]) -> list[str]:
    stem = want.rsplit("_", 1)[0]
    close = set(difflib.get_close_matches(want, list(seen), n=8, cutoff=0.6))
    close |= {g for g in seen if stem and (stem in g or g in want)}
    return sorted(seen[g] for g in close if g != want)


def collect_group(rows_by_site: dict[str, list[dict]], group: str,
                  platform: str | None = None) -> dict[str, Any]:
    """EPOSTESTS tasks tagged with *group*, latest run per platform (``jira_platform``)."""
    want = normalize_group(group)
    tasks: dict[str, dict[str, Any]] = {}
    seen: dict[str, str] = {}
    display = want
    for site, rows in rows_by_site.items():
        for row in rows:
            raw_task = str(row.get("task_id") or "")
            if not TASK_RE.match(raw_task):
                continue
            groups = row_groups(row.get("tests_group"))
            seen.update(groups)
            if want not in groups:
                continue
            plat = (row.get("jira_platform") or row.get("platform_generic_name") or "?").strip()
            if platform and platform.lower() not in plat.lower():
                continue
            display = groups[want]
            task = validate_task_id(raw_task)
            entry = tasks.setdefault(task, {
                "task_id": task,
                "test_name": row.get("name") or row.get("test_name"),
                "test_path": row.get("test_path") or row.get("path"),
                "test_type": row.get("testpath_level2"),
                "platforms": {},
            })
            run = _run_from_row(row, site)
            prev = entry["platforms"].get(plat)
            if prev is None or str(run["start_time"] or "") > str(prev["start_time"] or ""):
                entry["platforms"][plat] = run

    items = sorted(tasks.values(), key=lambda t: task_number(t["task_id"]))
    for item in items:
        statuses = [r["status"] for r in item["platforms"].values()]
        item["overall"] = ("Failed" if any(p.is_failure(s) for s in statuses)
                           else "Passed" if statuses and all(
                               (s or "").lower() == "passed" for s in statuses)
                           else "Other")
    return {
        "group": display,
        "tests": items,
        "platforms": sorted({pl for t in items for pl in t["platforms"]}),
        "counts": {
            "tests": len(items),
            "passed": sum(1 for t in items if t["overall"] == "Passed"),
            "failed": sum(1 for t in items if t["overall"] == "Failed"),
            "other": sum(1 for t in items if t["overall"] == "Other"),
        },
        "similar_groups": [] if items else _similar_groups(want, seen),
    }


def _run_order(run: dict[str, Any]) -> tuple[str, int]:
    run_id = str(run.get("run_id") or "")
    return str(run.get("start_time") or ""), int(run_id) if run_id.isdigit() else -1


def compare_run_statuses(previous: str | None, current: str | None) -> str:
    if previous is None:
        return "No previous run in window"
    previous_status = (previous or "").strip().lower()
    current_status = (current or "").strip().lower()
    previous_failed = p.is_failure(previous_status)
    current_failed = p.is_failure(current_status)
    if previous_status == "passed" and current_failed:
        return "Regressed"
    if previous_failed and current_status == "passed":
        return "Recovered"
    if previous_failed and current_failed:
        return "Still failing"
    if previous_status == "passed" and current_status == "passed":
        return "Still passing"
    if previous_status == current_status:
        return "Unchanged"
    return "Changed"


def collect_overview(rows_by_site: dict[str, list[dict]],
                     platform: str | None = None) -> dict[str, Any]:
    """Keep the latest two runs per EPOSTESTS task, site, and JIRA platform."""
    grouped: dict[tuple[str, str, str], dict[str, dict[str, Any]]] = {}
    metadata: dict[tuple[str, str, str], dict[str, Any]] = {}
    for site, rows in rows_by_site.items():
        for row in rows:
            raw_task = str(row.get("task_id") or "")
            if not TASK_RE.match(raw_task):
                continue
            jira_platform = (row.get("jira_platform")
                             or row.get("platform_generic_name") or "?").strip()
            if platform and platform.lower() not in jira_platform.lower():
                continue
            task_id = validate_task_id(raw_task)
            key = (task_id, site, jira_platform)
            run = _run_from_row(row, site)
            run_id = run["run_id"]
            if not run_id:
                continue
            grouped.setdefault(key, {})[run_id] = run
            item = metadata.setdefault(key, {
                "task_id": task_id,
                "test_name": row.get("name") or row.get("test_name"),
                "test_path": row.get("test_path") or row.get("path"),
                "groups": sorted(row_groups(row.get("tests_group")).values()),
                "site": site,
                "platform": jira_platform,
            })
            item["groups"] = sorted(set(item["groups"]) | set(row_groups(row.get("tests_group")).values()))

    results = []
    for key, runs_by_id in grouped.items():
        runs = sorted(runs_by_id.values(), key=_run_order)
        current = runs[-1]
        previous = runs[-2] if len(runs) > 1 else None
        results.append({
            **metadata[key],
            "current": current,
            "previous": previous,
            "change": compare_run_statuses(
                previous.get("status") if previous else None, current.get("status")),
        })

    results.sort(key=lambda item: (task_number(item["task_id"]), item["site"], item["platform"]))
    counts = {
        "rows": len(results),
        "tests": len({item["task_id"] for item in results}),
        "regressed": sum(item["change"] == "Regressed" for item in results),
        "recovered": sum(item["change"] == "Recovered" for item in results),
        "still_failing": sum(item["change"] == "Still failing" for item in results),
        "still_passing": sum(item["change"] == "Still passing" for item in results),
        "no_previous": sum(item["previous"] is None for item in results),
        "other_changes": sum(item["change"] in {"Changed", "Unchanged"} for item in results),
    }
    return {"results": results, "counts": counts}


def get_overview(tf: TestFarmClient, from_date: str, to_date: str,
                 sites: list[str], platform: str | None = None) -> dict[str, Any]:
    """Summarize latest-vs-previous runs across all EPOSTESTS groups."""
    rows_by_site: dict[str, list[dict]] = {}
    sources = []
    for site in sites:
        url = tf.testruns_history_url(from_date, to_date, "Any", site)
        sources.append(url)
        payload = tf.get_json(url, API_TIMEOUT)
        rows_by_site[site] = (payload.get("data") or []) if isinstance(payload, dict) else []
    return {
        **collect_overview(rows_by_site, platform),
        "from_date": from_date,
        "to_date": to_date,
        "branch": tf.s.branch,
        "sites": sites,
        "platform_filter": platform,
        "sources": sources,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }


def get_export_rows(tf: TestFarmClient, from_date: str, to_date: str,
                    sites: list[str], platform: str | None = None) -> list[dict[str, Any]]:
    """Fetch all matching run rows for a scheduled data export."""
    rows_by_site: dict[str, list[dict]] = {}
    for site in sites:
        url = tf.testruns_history_url(from_date, to_date, "Any", site)
        payload = tf.get_json(url, API_TIMEOUT)
        rows_by_site[site] = (payload.get("data") or []) if isinstance(payload, dict) else []
    rows = collect_export_rows(rows_by_site, platform)
    for row in rows:
        row["branch"] = tf.s.branch
        row["source_url"] = tf.run_url(row["run_id"])
    return rows


def _error_excerpt(text: str, lines: int) -> str:
    kept = [ln.rstrip() for ln in (text or "").splitlines() if ln.strip()]
    return "\n".join(kept[-lines:] if lines > 0 else kept)


def attach_group_details(tf: TestFarmClient, tests: list[dict], error_lines: int = 5) -> None:
    """Add ``detail`` (code, reason, failing step, error excerpt) to every failing platform run."""
    for test in tests:
        for plat, run in sorted(test["platforms"].items()):
            if not p.is_failure(run.get("status")) or not run.get("run_id"):
                continue
            try:
                d = fetch_run_detail(tf, run["run_id"], plat)
            except Exception as exc:
                run["detail"] = {"url": tf.run_url(run["run_id"]), "notes": [str(exc)]}
                continue
            run["detail"] = {
                "url": d["url"],
                "failed_step": d["failed_step"] or run.get("failed_step"),
                "reason": d["reason"] or p.failure_reason(run.get("failed_step")),
                "crash": d["crash"],
                "failing_step": d["failing_step"],
                "error_excerpt": _error_excerpt(d["error_details"], error_lines),
                "call_stack": _error_excerpt(d["call_stack"], error_lines),
                "notes": d["notes"],
            }


def get_group(tf: TestFarmClient, group: str, from_date: str, to_date: str,
              sites: list[str], platform: str | None = None) -> dict[str, Any]:
    """EPOSTESTS tests of a group that ran between *from_date* and *to_date*."""
    rows_by_site: dict[str, list[dict]] = {}
    sources = []
    for site in sites:
        url = tf.testruns_history_url(from_date, to_date, "Any", site)
        sources.append(url)
        payload = tf.get_json(url, API_TIMEOUT)
        rows_by_site[site] = (payload.get("data") or []) if isinstance(payload, dict) else []
    return {
        **collect_group(rows_by_site, group, platform),
        "from_date": from_date,
        "to_date": to_date,
        "branch": tf.s.branch,
        "sites": sites,
        "sources": sources,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }

