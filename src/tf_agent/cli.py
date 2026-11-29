"""Command-line entry point: ``tf-agent``."""

import argparse
import csv
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

from . import status as st
from .client import NotAuthenticated, TestFarmClient
from .config import DEFAULT_BRANCH, DEFAULT_CACHE_TTL, DEFAULT_DAYS, DEFAULT_REQUEST_DELAY, Settings
from .export_model import normalize_runs
from .ids import InvalidTaskId, validate_task_id
from .parsing import is_failure
from .report import render
from .state import ExportState

EXT = {"text": "txt", "json": "json", "md": "md"}


def _task(value: str) -> str:
    try:
        return validate_task_id(value)
    except InvalidTaskId as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def _group(value: str) -> str:
    name = st.normalize_group(value)
    if not re.fullmatch(r"[A-Z0-9_.\-]+", name):
        raise argparse.ArgumentTypeError(f"{value!r} is not a valid group name")
    return name


def _date(value: str) -> str:
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not a YYYY-MM-DD date") from None


def _common() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--format", choices=sorted(EXT), default="text", help="Output format.")
    p.add_argument("--out", type=Path, help="Write the output to this file or directory.")
    p.add_argument("--headed", action="store_true", help="Show the browser window.")
    p.add_argument("--branch", default=DEFAULT_BRANCH, help="Product branch (default trunk).")
    p.add_argument("--days", type=int, default=DEFAULT_DAYS, help="History window in days.")
    p.add_argument("--profile-dir", type=Path, help="Persistent browser profile directory.")
    p.add_argument("--credentials-id",
                   help="Also read credentials from <ID>_USR / <ID>_PSW env vars.")
    p.add_argument("--request-delay", type=float, default=DEFAULT_REQUEST_DELAY,
                   help="Minimum seconds between TestFarm requests.")
    p.add_argument("--cache-ttl", type=int, default=DEFAULT_CACHE_TTL,
                   help="Response cache lifetime in seconds (0 disables).")
    p.add_argument("--refresh", action="store_true", help="Ignore cached responses.")
    p.add_argument("--max-chars", type=int, default=4000,
                   help="Clip long logs in text output (0 = no clip).")
    return p


def parse_args(argv=None) -> argparse.Namespace:
    common = _common()
    ap = argparse.ArgumentParser(prog="tf-agent",
                                 description="TestFarm status agent for EPOSTESTS-# tasks.")
    sub = ap.add_subparsers(dest="command", required=True)

    sub.add_parser("login", parents=[common], help="Log in and save the browser session.")

    s = sub.add_parser("status", parents=[common], help="Current status of a task.")
    s.add_argument("task", type=_task, help="EPOSTESTS-<n>")
    s.add_argument("--platform", help="Keep only nodes containing this text (e.g. win, linux).")
    s.add_argument("--no-details", action="store_true",
                   help="Skip failing-step logs and call stacks.")

    h = sub.add_parser("history", parents=[common], help="Run timeline of a task.")
    h.add_argument("task", type=_task, help="EPOSTESTS-<n>")
    h.add_argument("--platform", help="Keep only nodes containing this text.")
    h.add_argument("--limit", type=int, default=40, help="Max rows (newest kept; 0 = all).")
    h.add_argument("--failures-only", action="store_true", help="Only failing runs.")

    o = sub.add_parser("onset", parents=[common], help="When did it start failing? Blinking?")
    o.add_argument("task", type=_task, help="EPOSTESTS-<n>")
    o.add_argument("--platform", help="Keep only nodes containing this text.")
    o.add_argument("--classify", type=int, default=0, metavar="N",
                   help="Open the first N failing runs to label Crash/Verify/Run/...")

    r = sub.add_parser("run", parents=[common], help="Details of one run.")
    target = r.add_mutually_exclusive_group(required=True)
    target.add_argument("run_id", nargs="?", help="TestFarm run id (t_id).")
    target.add_argument("--task", type=_task, help="Use the task's most recent run.")
    r.add_argument("--platform", default="", help="Platform hint for call-stack lookup.")

    g = sub.add_parser("group", parents=[common],
                       help="EPOSTESTS tests of a group (tests_group) that ran in a date range.")
    g.add_argument("group", type=_group, help="Group name, e.g. TOMOGRAPHY_A (leading @ optional).")
    g.add_argument("--from", dest="from_date", type=_date,
                   help="First run date YYYY-MM-DD (default: 7 days ago).")
    g.add_argument("--to", dest="to_date", type=_date, help="Last run date (default: today).")
    g.add_argument("--platform", help="Keep only platforms containing this text (e.g. linux, windows).")
    g.add_argument("--site", action="append", dest="sites",
                   help=f"TestFarm site; repeatable (default: {', '.join(st.EPOS_SITES)}).")
    g.add_argument("--status", choices=["all", "passed", "failed"], default="all",
                   help="Keep tests whose latest run overall is passed or failed (default all).")
    g.add_argument("--failures-only", action="store_const", const="failed", dest="status",
                   help="Alias for --status failed.")
    g.add_argument("--details", action="store_true",
                   help="For each failing run, add status code, reason, failing step and error excerpt.")
    g.add_argument("--error-lines", type=int, default=5,
                   help="Last N non-empty error-log lines kept with --details (0 = full log).")

    ov = sub.add_parser("overview", parents=[common],
                        help="Compare latest and previous EPOSTESTS runs across groups.")
    ov.add_argument("--site", action="append", dest="sites",
                    help=f"TestFarm site; repeatable (default: {', '.join(st.EPOS_SITES)}).")
    ov.add_argument("--platform", help="Keep only JIRA platforms containing this text.")

    pb = sub.add_parser("powerbi", parents=[common],
                        help="Export normalized TestFarm data for Power BI.")
    pb.add_argument("--site", action="append", dest="sites",
                    help=f"TestFarm site; repeatable (default: {', '.join(st.EPOS_SITES)}).")
    pb.add_argument("--platform", help="Keep only JIRA platforms containing this text.")
    pb.add_argument("--state-db", type=Path, default=Path("output/powerbi/state.sqlite"),
                    help="SQLite state path for idempotent collection.")
    pb.add_argument("--dry-run", action="store_true", help="Fetch and normalize without changing state.")
    return ap.parse_args(argv)


def _settings(args) -> Settings:
    s = Settings(branch=args.branch, days=args.days, request_delay=args.request_delay,
                 cache_ttl=args.cache_ttl, refresh=args.refresh, headed=args.headed,
                 credentials_id=args.credentials_id)
    if args.profile_dir:
        s.profile_dir = args.profile_dir
    return s


def _history_payload(tf, args) -> dict:
    cells, flakiness, source = st.fetch_history(tf, args.task, args.platform)
    return {"task_id": args.task, "test_name": st.resolve_task(tf, args.task).get("test_name"),
            "branch": args.branch, "days": args.days, "flakiness": flakiness, "source": source,
            "summary": st.summarize(cells), "cells": cells}


def _execute(tf: TestFarmClient, args) -> dict:
    if args.command == "status":
        return {"kind": "status", **st.get_status(tf, args.task, args.platform,
                                                   with_details=not args.no_details)}
    if args.command == "history":
        base = _history_payload(tf, args)
        rows = base.pop("cells")
        if args.failures_only:
            rows = [c for c in rows if is_failure(c["status"])]
        omitted = max(0, len(rows) - args.limit) if args.limit else 0
        return {"kind": "history", **base, "runs": rows[omitted:], "omitted": omitted}
    if args.command == "onset":
        base = _history_payload(tf, args)
        cells = base.pop("cells")
        classified = st.classify_runs(tf, cells, args.classify) if args.classify else []
        return {"kind": "onset", **base, "streaks": st.failure_streaks(cells),
                "classified": classified}
    if args.command == "overview":
        today = datetime.today()
        to_date = today.strftime("%Y-%m-%d")
        from_date = (today - timedelta(days=args.days)).strftime("%Y-%m-%d")
        return {"kind": "overview", **st.get_overview(
            tf, from_date, to_date, args.sites or st.EPOS_SITES, args.platform)}
    if args.command == "powerbi":
        today = datetime.today()
        to_date = today.strftime("%Y-%m-%d")
        from_date = (today - timedelta(days=args.days)).strftime("%Y-%m-%d")
        rows = st.get_export_rows(tf, from_date, to_date,
                                  args.sites or st.EPOS_SITES, args.platform)
        normalized = normalize_runs(rows)
        if args.dry_run:
            return {"kind": "powerbi", "rows": normalized, "changes": [],
                    "from_date": from_date, "to_date": to_date, "dry_run": True}
        state = ExportState(args.state_db)
        try:
            counts = {"updated": 0, "transitions": 0}
            for row in normalized:
                result = state.observe(row)
                counts = {key: counts[key] + result[key] for key in counts}
            return {"kind": "powerbi", "rows": state.runs(), "changes": state.status_changes(),
                    "from_date": from_date, "to_date": to_date, "dry_run": False,
                    "counts": {**counts, "fetched": len(normalized)}}
        finally:
            state.close()
    if args.command == "group":
        today = datetime.today()
        to_date = args.to_date or today.strftime("%Y-%m-%d")
        from_date = args.from_date or (today - timedelta(days=7)).strftime("%Y-%m-%d")
        if from_date > to_date:
            raise LookupError(f"--from {from_date} is after --to {to_date}")
        result = st.get_group(tf, args.group, from_date, to_date,
                              args.sites or st.EPOS_SITES, args.platform)
        if args.status != "all":
            result["tests"] = [t for t in result["tests"]
                               if t["overall"].lower() == args.status]
        result["status_filter"] = args.status
        if args.details:
            st.attach_group_details(tf, result["tests"], args.error_lines)
        return {"kind": "group", **result}
    run_id = args.run_id
    if not run_id:
        run_id = st.resolve_task(tf, args.task).get("run_id")
        if not run_id:
            raise LookupError(f"could not resolve a run for {args.task}")
    return {"kind": "run", "detail": st.fetch_run_detail(tf, run_id, args.platform)}


def _write(text: str, args, payload: dict) -> None:
    if not args.out:
        print(text)
        return
    path = args.out
    if path.is_dir() or not path.suffix:
        ident = (payload.get("task_id") or payload.get("group")
             or payload.get("branch")
                 or payload.get("detail", {}).get("run_id"))
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = path / f"{args.command}_{ident}_{stamp}.{EXT[args.format]}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")
    print(f"[tf-agent] wrote {path}", file=sys.stderr)


def _write_powerbi(payload: dict, args) -> None:
    if args.dry_run:
        print(f"[tf-agent] dry-run: {len(payload['rows'])} normalized row(s)")
        return
    output = args.out or Path("output/powerbi")
    output.mkdir(parents=True, exist_ok=True)
    runs_path = output / "runs.csv"
    changes_path = output / "status_changes.csv"
    run_fields = list(payload["rows"][0]) if payload["rows"] else [
        "task_id", "run_id", "test_name", "test_path", "groups", "branch", "site", "platform",
        "node", "status", "failed_step", "failure_reason", "start_time", "end_time",
        "elapsed_seconds", "observed_at", "source_url", "schema_version"]
    with runs_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=run_fields)
        writer.writeheader()
        writer.writerows(payload["rows"])
    change_fields = ["identity", "previous_status", "current_status", "observed_at"]
    with changes_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=change_fields)
        writer.writeheader()
        writer.writerows(payload["changes"])
    counts = payload["counts"]
    print(f"[tf-agent] wrote {len(payload['rows'])} run row(s), {len(payload['changes'])} status change(s) "
          f"to {output} (fetched={counts['fetched']} transitions={counts['transitions']})")


def main(argv=None) -> int:
    args = parse_args(argv)
    settings = _settings(args)
    try:
        if args.command == "login":
            print(TestFarmClient(settings).login())
            return 0
        with TestFarmClient(settings) as tf:
            payload = _execute(tf, args)
    except NotAuthenticated as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    except LookupError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if payload.get("kind") == "powerbi":
        _write_powerbi(payload, args)
    else:
        _write(render(payload, args.format, args.max_chars), args, payload)
    return 0
