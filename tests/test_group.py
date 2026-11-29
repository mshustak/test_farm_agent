from tf_agent import status as st
from tf_agent.cli import parse_args
from tf_agent.report import render

ROWS = {
    "Israel": [
        {"task_id": "EPOSTESTS-20", "name": "Tomo B", "tests_group": "@Tomography_A",
         "jira_platform": "Linux 64 RE8", "status": "Failed", "id": 2, "failed_step": "V3",
         "start_time_nosec": "2026-11-18 01:00"},
        {"task_id": "EPOSTESTS-20", "name": "Tomo B", "tests_group": "@Tomography_A",
         "jira_platform": "Linux 64 RE8", "status": "Passed", "id": 1,
         "start_time_nosec": "2026-11-17 01:00"},
        {"task_id": "EPOSTESTS-3", "name": "Tomo A", "tests_group": "@Tomography_A,@Nightly",
         "jira_platform": "Linux 64 RE8", "status": "Passed", "id": 3,
         "start_time_nosec": "2026-11-18 02:00"},
        {"task_id": "SKUATESTS-9", "name": "Other", "tests_group": "@Tomography_A",
         "jira_platform": "Linux 64 RE8", "status": "Passed", "id": 4},
        {"task_id": "EPOSTESTS-5", "name": "Not in group", "tests_group": "@Tomography_B",
         "jira_platform": "Linux 64 RE8", "status": "Passed", "id": 5},
    ],
    "Pau": [
        {"task_id": "EPOSTESTS-3", "name": "Tomo A", "tests_group": "@Tomography_A",
         "jira_platform": "Windows 11 64 ", "status": "Passed", "id": 6,
         "start_time_nosec": "2026-11-18 03:00"},
    ],
}


def test_collect_group_filters_and_latest_run():
    res = st.collect_group(ROWS, "@TOMOGRAPHY_A")
    assert res["group"] == "Tomography_A"
    assert [t["task_id"] for t in res["tests"]] == ["EPOSTESTS-3", "EPOSTESTS-20"]
    t20 = res["tests"][1]
    assert t20["platforms"]["Linux 64 RE8"]["run_id"] == "2" and t20["overall"] == "Failed"
    t3 = res["tests"][0]
    assert set(t3["platforms"]) == {"Linux 64 RE8", "Windows 11 64"}
    assert t3["platforms"]["Windows 11 64"]["site"] == "Pau" and t3["overall"] == "Passed"
    assert res["platforms"] == ["Linux 64 RE8", "Windows 11 64"]
    assert res["counts"] == {"tests": 2, "passed": 1, "failed": 1, "other": 0}


def test_collect_group_platform_filter():
    res = st.collect_group(ROWS, "tomography_a", platform="windows")
    assert [t["task_id"] for t in res["tests"]] == ["EPOSTESTS-3"]


def test_collect_group_similar_when_empty():
    res = st.collect_group(ROWS, "TOMOGRAPHY_C")
    assert res["tests"] == []
    assert {"Tomography_A", "Tomography_B"} <= set(res["similar_groups"])


def test_group_render():
    payload = {"kind": "group", **st.collect_group(ROWS, "TOMOGRAPHY_A"), "from_date": "2026-11-17",
               "to_date": "2026-11-18", "branch": "trunk", "sites": ["Israel", "Pau"]}
    text = render(payload, "text")
    assert "EPOSTESTS-20" in text and "Failed V3" in text
    assert "| EPOSTESTS-3 | Passed |" in render(payload, "md")


def test_group_cli_args():
    args = parse_args(["group", "@tomography_a", "--from", "2026-11-01", "--site", "Pau"])
    assert (args.group, args.from_date, args.sites) == ("TOMOGRAPHY_A", "2026-11-01", ["Pau"])
    assert (args.status, args.details, args.error_lines) == ("all", False, 5)
    assert parse_args(["group", "X", "--failures-only"]).status == "failed"
    assert parse_args(["group", "X", "--status", "passed", "--details"]).details


def test_attach_group_details(monkeypatch):
    class FakeTF:
        def run_url(self, run_id):
            return f"http://x/{run_id}"

    def fake_detail(tf, run_id, platform="", want_log=True):
        return {"url": f"http://x/{run_id}", "failed_step": "O2", "reason": "Other", "crash": False,
                "failing_step": "run 2D pencils", "error_details": "a\n\nb\nc\nd",
                "call_stack": "", "notes": []}

    monkeypatch.setattr(st, "fetch_run_detail", fake_detail)
    tests = st.collect_group(ROWS, "TOMOGRAPHY_A")["tests"]
    st.attach_group_details(FakeTF(), tests, error_lines=2)
    failing = tests[1]["platforms"]["Linux 64 RE8"]["detail"]
    assert failing["failed_step"] == "O2" and failing["error_excerpt"] == "c\nd"
    assert "detail" not in tests[0]["platforms"]["Linux 64 RE8"]
    payload = {"kind": "group", "group": "Tomography_A", "tests": tests, "platforms": ["Linux 64 RE8"],
               "counts": {"tests": 2, "passed": 1, "failed": 1, "other": 0}, "from_date": "a",
               "to_date": "b", "branch": "trunk", "sites": ["Israel"], "status_filter": "all"}
    assert "run 2D pencils" in render(payload, "text")
    assert "## Failure details" in render(payload, "md")
