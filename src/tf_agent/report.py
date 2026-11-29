"""Render payloads (status / history / onset / run) as text, JSON or Markdown."""

import json
from typing import Any

from .parsing import is_failure


def _flak(score: float | None) -> str:
    return f"{score:.1f}/10" if score is not None else "n/a"


def _clip(text: str, limit: int) -> str:
    text = (text or "").strip()
    if limit and len(text) > limit:
        return text[:limit].rstrip() + "\n...[clipped; full text in JSON output]"
    return text


def _build(detail: dict) -> str:
    b = detail.get("build") or {}
    return f"{b.get('sha') or 'n/a'}|{b.get('count') or '?'}|{b.get('when') or '?'}"


# -- text ------------------------------------------------------------------ #
def _summary_lines(payload: dict) -> list[str]:
    s = payload["summary"]
    lines = [f"window: last {payload['days']} day(s) [{s['first_run_date']} .. {s['last_run_date']}]",
             f"runs={s['runs']} passed={s['passed']} failed={s['failed']} flips={s['flips']} "
             f"flakiness={_flak(payload.get('flakiness'))}"]
    if s["first_failure"]:
        f, last = s["first_failure"], s["last_failure"]
        lines.append(f"first failure: {f['date']} (run {f['run_id']}, {f['node']})")
        lines.append(f"last failure:  {last['date']} (run {last['run_id']}, {last['node']})")
    else:
        lines.append("no failure in this window")
    return lines


def _detail_text(d: dict, max_chars: int, indent: str = "") -> list[str]:
    out = [f"{indent}run {d.get('run_id')}  {d.get('url', '')}"]
    if "failed_step" in d:
        out.append(f"{indent}status_code={d.get('failed_step') or 'n/a'} "
                   f"reason={d.get('reason') or 'n/a'} crash={d.get('crash')}")
        out.append(f"{indent}start_time={d.get('start_time') or 'n/a'} build={_build(d)}")
    if d.get("failing_step"):
        out.append(f"{indent}failing step: {d['failing_step']}")
    if d.get("error_details"):
        out += [f"{indent}--- error details ---", _clip(d["error_details"], max_chars)]
    if d.get("call_stack"):
        out += [f"{indent}--- call stack ---", _clip(d["call_stack"], max_chars)]
    out += [f"{indent}note: {n}" for n in d.get("notes") or []]
    return out


def _rows_text(cells: list[dict]) -> list[str]:
    out = [f"{'date':<12}{'run':<12}{'status':<9}node"]
    out += [f"{c['date']:<12}{c['run_id']:<12}{c['status']:<9}{c['node']}" for c in cells]
    return out


def _plat_cell(run: dict | None) -> str:
    if not run:
        return "-"
    code = f" {run['failed_step']}" if run.get("failed_step") else ""
    return f"{run.get('status') or '?'}{code} (run {run.get('run_id') or '?'})"


def _group_header(payload: dict) -> str:
    c = payload["counts"]
    shown = payload.get("status_filter", "all")
    return (f"{c['tests']} test(s) ran in [{payload['from_date']} .. {payload['to_date']}] "
            f"branch={payload['branch']} sites={','.join(payload['sites'])}: passed={c['passed']} "
            f"failed={c['failed']} other={c['other']}"
            + (f"; showing {shown}: {len(payload['tests'])}" if shown != "all" else ""))


def _group_text(payload: dict) -> str:
    plats = payload["platforms"]
    lines = [f"group {payload['group']}", _group_header(payload), ""]
    if not payload["tests"] and payload["counts"]["tests"]:
        lines.append(f"no test matches --status {payload.get('status_filter')}")
        return "\n".join(lines)
    if not payload["tests"]:
        lines.append("no EPOSTESTS test of this group ran in the date range; check the name "
                     "or widen --from/--to")
        if payload.get("similar_groups"):
            lines.append("similar groups seen: " + ", ".join(payload["similar_groups"]))
        return "\n".join(lines)
    lines.append(f"{'task':<18}{'overall':<9}" + "".join(f"{pl:<34}" for pl in plats) + "name")
    for t in payload["tests"]:
        lines.append(f"{t['task_id']:<18}{t['overall']:<9}"
                     + "".join(f"{_plat_cell(t['platforms'].get(pl)):<34}" for pl in plats)
                     + (t.get("test_name") or ""))
        for pl, run in sorted(t["platforms"].items()):
            d = run.get("detail")
            if not d:
                continue
            lines.append(f"    [{pl}] {d.get('failed_step') or '?'} {d.get('reason') or ''}"
                         f" | step: {(d.get('failing_step') or '').replace(chr(10), ' / ')}"
                         f" | {d.get('url', '')}")
            lines += ["      " + ln for ln in (d.get("error_excerpt") or "").splitlines()]
            lines += ["      stack: " + ln for ln in (d.get("call_stack") or "").splitlines()]
            lines += [f"      note: {n}" for n in d.get("notes") or []]
    return "\n".join(lines)


def _group_md(payload: dict) -> str:
    plats = payload["platforms"]
    out = [f"# Group {payload['group']}", "", f"- {_group_header(payload)}", ""]
    if not payload["tests"] and payload["counts"]["tests"]:
        return "\n".join(out + [f"_No test matches status {payload.get('status_filter')}._"]) + "\n"
    if not payload["tests"]:
        out.append("_No EPOSTESTS test of this group ran in the date range._")
        if payload.get("similar_groups"):
            out.append("\nSimilar groups seen: " + ", ".join(payload["similar_groups"]))
        return "\n".join(out) + "\n"
    out.append("| Task | Overall | " + " | ".join(plats) + " | Name | Path |")
    out.append("|---" * (len(plats) + 4) + "|")
    for t in payload["tests"]:
        out.append(f"| {t['task_id']} | {t['overall']} | "
                   + " | ".join(_md_cell(_plat_cell(t['platforms'].get(pl))) for pl in plats)
                   + f" | {_md_cell(t.get('test_name'))} | {_md_cell(t.get('test_path'))} |")
    detailed = [(t, pl, run) for t in payload["tests"]
                for pl, run in sorted(t["platforms"].items()) if run.get("detail")]
    if detailed:
        out += ["", "## Failure details"]
    for t, pl, run in detailed:
        d = run["detail"]
        out += ["", f"### {t['task_id']} on {pl}: [{d.get('failed_step') or '?'} "
                f"{d.get('reason') or ''}]({d.get('url', '')})", ""]
        if d.get("failing_step"):
            out.append(f"- **Failing step:** {_md_cell(d['failing_step'])}")
        out += [f"- _Note:_ {n}" for n in d.get("notes") or []]
        for title, key in (("Error", "error_excerpt"), ("Call stack", "call_stack")):
            if d.get(key):
                out += ["", f"{title}:", "```text", d[key].replace("```", "'''"), "```"]
    return "\n".join(out) + "\n"


def _overview_header(payload: dict) -> str:
    counts = payload["counts"]
    return (f"{counts['tests']} tests, {counts['rows']} site/platform rows in "
            f"[{payload['from_date']} .. {payload['to_date']}] branch={payload['branch']} "
            f"sites={','.join(payload['sites'])}; regressed={counts['regressed']} "
            f"recovered={counts['recovered']} still_failing={counts['still_failing']} "
            f"no_previous={counts['no_previous']}")


def _overview_run(run: dict | None) -> str:
    if not run:
        return "-"
    return (f"{run.get('status') or 'Unknown'} "
            f"({run.get('start_time') or '?'}; run {run.get('run_id') or '?'})")


def _overview_text(payload: dict) -> str:
    lines = ["EPOSTESTS overview", _overview_header(payload), ""]
    if not payload["results"]:
        lines.append("no EPOSTESTS runs found in this branch and date window")
        return "\n".join(lines)
    lines.append(f"{'task':<18}{'site':<10}{'platform':<22}{'change':<25}"
                 f"{'previous':<42}{'latest':<42}test")
    for item in payload["results"]:
        lines.append(f"{item['task_id']:<18}{item['site']:<10}{item['platform']:<22}"
                     f"{item['change']:<25}{_overview_run(item['previous']):<42}"
                     f"{_overview_run(item['current']):<42}{item.get('test_name') or ''}")
    return "\n".join(lines)


def _overview_md(payload: dict) -> str:
    out = ["# EPOSTESTS Overview", "", f"- {_overview_header(payload)}", ""]
    if not payload["results"]:
        return "\n".join(out + ["_No EPOSTESTS runs found in this branch and date window._"]) + "\n"
    out += ["| Task | Groups | Test | Site | Platform | Previous | Latest | Change |",
            "|---|---|---|---|---|---|---|---|"]
    for item in payload["results"]:
        out.append(f"| {item['task_id']} | {_md_cell(', '.join(item['groups']))} "
                   f"| {_md_cell(item.get('test_name'))} | {item['site']} | {_md_cell(item['platform'])} "
                   f"| {_md_cell(_overview_run(item['previous']))} "
                   f"| {_md_cell(_overview_run(item['current']))} | {item['change']} |")
    return "\n".join(out) + "\n"


def render_text(payload: dict[str, Any], max_chars: int = 4000) -> str:
    kind = payload["kind"]
    if kind == "run":
        return "\n".join(_detail_text(payload["detail"], max_chars))
    if kind == "group":
        return _group_text(payload)
    if kind == "overview":
        return _overview_text(payload)

    head = f"{payload['task_id']}" + (f"  {payload['test_name']}" if payload.get("test_name") else "")
    lines = [head]
    if kind == "status":
        lines.append(f"overall: {payload['overall'].upper()}   flakiness: "
                     f"{_flak(payload['flakiness'])}" + ("  (FLAKY)" if payload["flaky"] else ""))
        lines.append(f"task page: {payload['task_url']}")
        lines += _summary_lines(payload)
        lines.append("")
        lines.append("latest run per node:")
        for n in payload["nodes"]:
            lines.append(f"  {n['node']:<28}{n['status']:<9}{n['date']}  run {n['run_id']}")
            if n.get("detail"):
                lines += _detail_text(n["detail"], max_chars, indent="    ")
        if not payload["nodes"]:
            lines.append("  (no runs found in the window)")
    elif kind == "history":
        lines += _summary_lines(payload)
        lines.append("")
        rows = payload["runs"]
        if payload.get("omitted"):
            lines.append(f"... {payload['omitted']} older row(s) omitted (--limit)")
        lines += _rows_text(rows)
    elif kind == "onset":
        lines += _summary_lines(payload)
        streaks = payload["streaks"]
        if not streaks:
            lines.append("\nno failure streak in this window; widen with --days")
        else:
            lines.append(f"\nfailure streaks ({len(streaks)}); many 1-run streaks = blinking, "
                         "one long streak = regression:")
            for st in streaks:
                span = (st["start_date"] if st["start_date"] == st["end_date"]
                        else f"{st['start_date']}..{st['end_date']}")
                lines.append(f"  {span:<24}{st['runs']:>3} run(s)  {st['node']}  "
                             f"first_run={st['run_ids'][0]}" + ("  (ongoing)" if st.get("ongoing") else ""))
        for c in payload.get("classified") or []:
            lines.append(f"  {c['date']:<12}{c['run_id']:<12}{(c.get('failed_step') or '?'):<7}"
                         f"{(c.get('reason') or 'unknown'):<9}{c.get('build_sha') or ''}")
    return "\n".join(lines)


# -- markdown -------------------------------------------------------------- #
def _md_cell(value: Any) -> str:
    return str(value if value is not None else "").replace("|", "\\|").replace("\n", " ")


def _detail_md(d: dict, level: str = "###") -> list[str]:
    out = [f"{level} Run [{d.get('run_id')}]({d.get('url', '')})", ""]
    if "failed_step" in d:
        out += [f"- **Status code:** {d.get('failed_step') or 'n/a'}",
                f"- **Reason:** {d.get('reason') or 'n/a'}",
                f"- **Crash:** {d.get('crash')}",
                f"- **Start time:** {d.get('start_time') or 'n/a'}",
                f"- **Build:** `{_build(d)}`"]
    if d.get("failing_step"):
        out.append(f"- **Failing step:** {_md_cell(d['failing_step'])}")
    out += [f"- _Note:_ {n}" for n in d.get("notes") or []]
    for title, key in (("Error details", "error_details"), ("Call stack", "call_stack")):
        if d.get(key):
            out += ["", f"<details><summary>{title}</summary>", "", "```text",
                    d[key].replace("```", "'''"), "```", "", "</details>"]
    out.append("")
    return out


def _summary_md(payload: dict) -> list[str]:
    s = payload["summary"]
    out = [f"- **Window:** last {payload['days']} day(s) ({s['first_run_date']} .. {s['last_run_date']})",
           f"- **Runs:** {s['runs']} (passed {s['passed']}, failed {s['failed']}, flips {s['flips']})",
           f"- **Flakiness:** {_flak(payload.get('flakiness'))}"]
    if s["first_failure"]:
        out.append(f"- **First failure:** {s['first_failure']['date']} "
                   f"(run {s['first_failure']['run_id']}, {s['first_failure']['node']})")
        out.append(f"- **Last failure:** {s['last_failure']['date']} "
                   f"(run {s['last_failure']['run_id']}, {s['last_failure']['node']})")
    return out


def render_markdown(payload: dict[str, Any]) -> str:
    kind = payload["kind"]
    if kind == "run":
        return "\n".join(_detail_md(payload["detail"], "#"))
    if kind == "group":
        return _group_md(payload)
    if kind == "overview":
        return _overview_md(payload)

    title = payload["task_id"] + (f": {payload['test_name']}" if payload.get("test_name") else "")
    out = [f"# {title}", ""]
    if kind == "status":
        out += [f"- **Overall:** {payload['overall']}" + (" (flaky)" if payload["flaky"] else ""),
                f"- **Task page:** <{payload['task_url']}>", f"- **Branch:** {payload['branch']}"]
        out += _summary_md(payload)
        out += ["", "## Latest run per node", "", "| Node | Status | Date | Run |", "|---|---|---|---|"]
        out += [f"| {_md_cell(n['node'])} | {n['status']} | {n['date']} | {n['run_id']} |"
                for n in payload["nodes"]]
        out.append("")
        for n in payload["nodes"]:
            if n.get("detail"):
                out += [f"## Failure on {n['node']}", ""] + _detail_md(n["detail"])
    elif kind == "history":
        out += _summary_md(payload)
        out += ["", "| Date | Run | Status | Node |", "|---|---|---|---|"]
        out += [f"| {c['date']} | {c['run_id']} "
                f"| {'**' + c['status'] + '**' if is_failure(c['status']) else c['status']} "
                f"| {_md_cell(c['node'])} |" for c in payload["runs"]]
    elif kind == "onset":
        out += _summary_md(payload)
        out += ["", "## Failure streaks", "", "| Start | End | Runs | Node | First run | Ongoing |",
                "|---|---|---|---|---|---|"]
        out += [f"| {s['start_date']} | {s['end_date']} | {s['runs']} | {_md_cell(s['node'])} "
                f"| {s['run_ids'][0]} | {'yes' if s.get('ongoing') else ''} |" for s in payload["streaks"]]
        if payload.get("classified"):
            out += ["", "## Classified failing runs", "", "| Date | Run | Code | Reason | Build |",
                    "|---|---|---|---|---|"]
            out += [f"| {c['date']} | {c['run_id']} | {c.get('failed_step') or ''} "
                    f"| {c.get('reason') or ''} | {c.get('build_sha') or ''} |"
                    for c in payload["classified"]]
    return "\n".join(out) + "\n"


def render(payload: dict[str, Any], fmt: str, max_chars: int = 4000) -> str:
    if fmt == "json":
        return json.dumps(payload, indent=2)
    if fmt == "md":
        return render_markdown(payload)
    return render_text(payload, max_chars)
