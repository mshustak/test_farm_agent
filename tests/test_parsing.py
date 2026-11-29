from tf_agent import parsing as p
from tf_agent import status as st

HISTORY_HTML = """
<span title="flakiness (blinking) score">Flakiness&nbsp;6.5 / 10</span>
<table>
<tr><td>2026-11-10</td>
<td class="Passed" id="testHistory" rel="100" node-tag="tf-win11-3"></td>
<td class="Passed" id="testHistory" rel="101" node-tag="tf-linux-1"></td></tr>
<tr><td>2026-11-11</td>
<td class="Failed" id="testHistory" rel="102" node-tag="tf-win11-3"></td>
<td class="Running" id="testHistory" rel="103" node-tag="tf-linux-1"></td></tr>
<tr><td>2026-11-12</td>
<td class="Error" id="testHistory" rel="104" node-tag="tf-win11-3"></td>
<td class="Passed" id="testHistory" rel="105" node-tag="tf-linux-1"></td></tr>
</table>
"""

FALLBACK_HTML = """
<td>2026-11-12</td>
<td data-x="1" class="Failed" title="t" rel="7" node-tag="nodeA"></td>
"""

RUN_HTML = """
<html><head><title> EPOS smoke test </title></head><body>
<a href="/api/history?t_id=555&test_id=99">h</a>
<th>Start Time</th><td class="x"> 2026-11-12 03:14 </td>
<p>Builds (id: HEAD|62440|c48f0689786|20260624-1635)</p>
<td class="status">C14</td>
<div id="CrashInfo"><table><tr><td>Crash File</td><td>dump.dmp</td></tr></table></div>
<div id="fullCrashInfo"><table>
<tr><td>Crash File</td><td>dump.dmp</td></tr>
<tr><td>Stack</td><td>frame_a<br>frame_b</td></tr>
</table></div>
</body></html>
"""


def test_parse_history_cells_and_normalize():
    cells = p.parse_history_cells(HISTORY_HTML)
    assert len(cells) == 6
    assert cells[2] == {"date": "2026-11-11", "run_id": "102", "status": "Failed", "node": "tf-win11-3"}
    norm = p.normalize_cells(cells)
    assert [c["run_id"] for c in norm] == ["100", "101", "102", "104", "105"]
    assert [c["run_id"] for c in p.normalize_cells(cells, platform="linux")] == ["101", "105"]
    assert [c["run_id"] for c in p.normalize_cells(cells, since="2026-11-12")] == ["104", "105"]


def test_fallback_cells():
    assert p.parse_history_cells(FALLBACK_HTML) == [
        {"date": "2026-11-12", "run_id": "7", "status": "Failed", "node": "nodeA"}]


def test_flakiness():
    assert p.parse_flakiness(HISTORY_HTML) == 6.5
    assert p.parse_flakiness("nothing") is None


def test_run_page_parsing():
    assert p.parse_status_code("<td>O2</td>") == "O2"
    assert p.parse_status_code("(x12)") == "X12"
    assert p.failure_reason("O2") == "Other"
    assert p.parse_status_code(RUN_HTML) == "C14"
    assert p.failure_reason("C14") == "Crash"
    assert p.parse_step_number("C14") == 14
    assert p.parse_build(RUN_HTML) == {"ref": "HEAD", "count": 62440, "sha": "c48f0689786",
                                       "when": "20260624-1635"}
    assert p.parse_start_time(RUN_HTML) == "2026-11-12 03:14"
    assert p.parse_end_time("<th>End Time</th><td>2026-11-12 04:14</td>") == "2026-11-12 04:14"
    assert p.elapsed_seconds("2026-11-12 03:14", "2026-11-12 04:14") == 3600
    assert p.looks_like_crash(RUN_HTML)
    assert p.windows_crash_stack(RUN_HTML) == "Crash File: dump.dmp\nStack:\n  frame_a\n  frame_b"
    assert p.parse_task_page(RUN_HTML) == {"run_id": "555", "test_id": "99",
                                           "test_name": "EPOS smoke test"}


def test_timestamp_normalization_rejects_unknown_duration():
    assert p.normalize_timestamp("2026-11-12 03:14") == "2026-11-12T03:14:00"
    assert p.elapsed_seconds("unknown", "2026-11-12 04:14") is None
    assert p.elapsed_seconds("2026-11-12 04:14", "2026-11-12 03:14") is None


def test_log_html_to_text():
    assert p.log_html_to_text("a<br>b &amp; <i>c</i>\x01\n\n\n\nd") == "a\nb & c\n\nd"
    assert p.log_html_to_text("abcdef", max_chars=3).startswith("abc\n")


def test_failing_step_title():
    steps = [{"order": 3, "step_name": "Click OK", "type": "RUN"},
             {"order": 4, "step_name": "Widget missing", "type": "ERROR"},
             {"order": 5, "step_name": "next", "type": "RUN"}]
    assert p.failing_step_title(steps, 3) == "Click OK\nWidget missing"
    assert p.failing_step_title(steps, 9) == "(step 9 not found)"


def test_summary_streaks_latest():
    cells = p.normalize_cells(p.parse_history_cells(HISTORY_HTML))
    s = st.summarize(cells)
    assert (s["runs"], s["passed"], s["failed"]) == (5, 3, 2)
    assert s["first_failure"]["run_id"] == "102"
    streaks = st.failure_streaks(cells)
    assert len(streaks) == 1
    assert streaks[0]["run_ids"] == ["102", "104"] and streaks[0]["ongoing"]
    latest = {c["node"]: c["status"] for c in st.latest_by_node(cells)}
    assert latest == {"tf-win11-3": "Error", "tf-linux-1": "Passed"}


def test_login_page_detection():
    assert p.looks_like_login_page('<form id="testfarmLogin">')
    assert not p.looks_like_login_page(RUN_HTML)
