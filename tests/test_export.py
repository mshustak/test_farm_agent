from tf_agent.export_model import normalize_runs
from tf_agent.state import ExportState


def _run(status="Passed"):
    return {
        "task_id": "EPOSTESTS-1", "run_id": "42", "test_name": "Smoke",
        "groups": ["Workflow_A"], "branch": "trunk", "site": "Israel",
        "platform": "Linux 64 RE8", "node": "Linux Intel", "status": status,
        "start_time": "2026-11-23 01:00", "end_time": "2026-11-23 01:30",
        "source_url": "http://testfarm/run/42",
    }


def test_normalize_runs_creates_flat_powerbi_row():
    row = normalize_runs([_run()], observed_at="2026-11-23 02:00")[0]
    assert row["groups"] == "Workflow_A"
    assert row["start_time"] == "2026-11-23T01:00:00"
    assert row["elapsed_seconds"] == 1800
    assert row["failure_reason"] is None


def test_state_records_only_distinct_status_transitions(tmp_path):
    state = ExportState(tmp_path / "state.sqlite")
    try:
        passed = normalize_runs([_run()], observed_at="2026-11-23 02:00")[0]
        assert state.observe(passed)["transitions"] == 1
        assert state.observe(passed)["transitions"] == 0
        failed = normalize_runs([_run("Failed")], observed_at="2026-11-24 02:00")[0]
        assert state.observe(failed)["transitions"] == 1
        changes = state.status_changes()
        assert [(c["previous_status"], c["current_status"]) for c in changes] == [
            (None, "Passed"), ("Passed", "Failed")]
    finally:
        state.close()
