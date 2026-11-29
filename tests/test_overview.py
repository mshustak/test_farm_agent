from tf_agent import status as st
from tf_agent.cli import parse_args
from tf_agent.report import render

ROWS = {
    "Israel": [
        {"task_id": "EPOSTESTS-1", "name": "Recovered test", "tests_group": "@Workflow_A",
         "jira_platform": "Linux 64 RE8", "platform": "Linux Intel", "status": "Failed",
         "id": 10, "start_time_nosec": "2026-11-17 01:00"},
        {"task_id": "EPOSTESTS-1", "name": "Recovered test", "tests_group": "@Workflow_A",
         "jira_platform": "Linux 64 RE8", "platform": "Linux Intel", "status": "Passed",
         "id": 11, "start_time_nosec": "2026-11-18 01:00"},
        {"task_id": "EPOSTESTS-1", "name": "Recovered test", "tests_group": "@Workflow_A",
         "jira_platform": "Windows 11 64", "platform": "Windows 11", "status": "Passed",
         "id": 12, "start_time_nosec": "2026-11-18 02:00"},
        {"task_id": "EPOSTESTS-2", "name": "Still failing", "tests_group": "@Tomography_A",
         "jira_platform": "Linux 64 RE8", "platform": "Linux Intel", "status": "Error",
         "id": 20, "start_time_nosec": "2026-11-17 01:00"},
        {"task_id": "EPOSTESTS-2", "name": "Still failing", "tests_group": "@Tomography_A",
         "jira_platform": "Linux 64 RE8", "platform": "Linux Intel", "status": "Failed",
         "id": 21, "start_time_nosec": "2026-11-18 01:00"},
        {"task_id": "EPOSTESTS-3", "name": "Regressed", "tests_group": "@Workflow_B",
         "jira_platform": "Linux 64 RE8", "platform": "Linux Intel", "status": "Passed",
         "id": 30, "start_time_nosec": "2026-11-17 01:00"},
        {"task_id": "EPOSTESTS-3", "name": "Regressed", "tests_group": "@Workflow_B",
         "jira_platform": "Linux 64 RE8", "platform": "Linux Intel", "status": "Failed",
         "id": 31, "start_time_nosec": "2026-11-18 01:00"},
        {"task_id": "EPOSTESTS-4", "name": "No previous run", "tests_group": "@Workflow_C",
         "jira_platform": "Linux 64 RE8", "platform": "Linux Intel", "status": "Passed",
         "id": 40, "start_time_nosec": "2026-11-18 01:00"},
        {"task_id": "EPOSTESTS-5", "name": "Still passing", "tests_group": "@Workflow_C",
         "jira_platform": "Linux 64 RE8", "platform": "Linux Intel", "status": "Passed",
         "id": 50, "start_time_nosec": "2026-11-17 01:00"},
        {"task_id": "EPOSTESTS-5", "name": "Still passing", "tests_group": "@Workflow_C",
         "jira_platform": "Linux 64 RE8", "platform": "Linux Intel", "status": "Passed",
         "id": 51, "start_time_nosec": "2026-11-18 01:00"},
        {"task_id": "SKUATESTS-9", "name": "Not EPOS", "tests_group": "@Workflow_C",
         "jira_platform": "Linux 64 RE8", "status": "Failed", "id": 90,
         "start_time_nosec": "2026-11-18 01:00"},
    ],
    "Pau": [
        {"task_id": "EPOSTESTS-1", "name": "Recovered test", "tests_group": "@Workflow_A",
         "jira_platform": "Linux 64 RE8", "platform": "Linux GPU", "status": "Passed",
         "id": 13, "start_time_nosec": "2026-11-18 03:00"},
    ],
}


def test_collect_overview_latest_previous_and_branch_independent_rows():
    result = st.collect_overview(ROWS)
    rows = {(item["task_id"], item["site"], item["platform"]): item
            for item in result["results"]}

    linux = rows[("EPOSTESTS-1", "Israel", "Linux 64 RE8")]
    assert linux["previous"]["run_id"] == "10"
    assert linux["current"]["run_id"] == "11"
    assert linux["change"] == "Recovered"
    assert linux["groups"] == ["Workflow_A"]

    windows = rows[("EPOSTESTS-1", "Israel", "Windows 11 64")]
    assert windows["previous"] is None
    assert windows["change"] == "No previous run in window"

    pau = rows[("EPOSTESTS-1", "Pau", "Linux 64 RE8")]
    assert pau["current"]["run_id"] == "13"
    assert pau["site"] == "Pau"

    assert rows[("EPOSTESTS-2", "Israel", "Linux 64 RE8")]["change"] == "Still failing"
    assert rows[("EPOSTESTS-3", "Israel", "Linux 64 RE8")]["change"] == "Regressed"
    assert rows[("EPOSTESTS-5", "Israel", "Linux 64 RE8")]["change"] == "Still passing"
    assert result["counts"] == {
        "rows": 7,
        "tests": 5,
        "regressed": 1,
        "recovered": 1,
        "still_failing": 1,
        "still_passing": 1,
        "no_previous": 3,
        "other_changes": 0,
    }


def test_collect_overview_platform_filter():
    result = st.collect_overview(ROWS, platform="windows")
    assert [(item["task_id"], item["platform"]) for item in result["results"]] == [
        ("EPOSTESTS-1", "Windows 11 64")]


def test_overview_cli_accepts_branch_and_sites():
    args = parse_args(["overview", "--branch", "V15.2", "--days", "30", "--site", "Pau"])
    assert args.command == "overview"
    assert args.branch == "V15.2"
    assert args.days == 30
    assert args.sites == ["Pau"]


def test_overview_render_formats():
    payload = {
        "kind": "overview",
        **st.collect_overview(ROWS),
        "branch": "trunk",
        "from_date": "2026-11-17",
        "to_date": "2026-11-18",
        "sites": ["Israel", "Pau"],
    }
    text = render(payload, "text")
    markdown = render(payload, "md")
    assert "branch=trunk" in text
    assert "Regressed" in text and "Recovered" in text
    assert "| EPOSTESTS-3 | Workflow_B | Regressed |" in markdown
    assert "| Previous | Latest | Change |" in markdown
