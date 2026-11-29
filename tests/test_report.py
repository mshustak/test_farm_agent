import json

from tf_agent.report import render

STATUS = {
    "kind": "status", "task_id": "EPOSTESTS-1", "test_name": "Smoke", "task_url": "http://x/t",
    "latest_run_id": "2", "branch": "trunk", "days": 90, "overall": "Failed",
    "flakiness": 5.0, "flaky": True, "source": "http://x/s", "generated_at": "now",
    "summary": {"runs": 2, "passed": 1, "failed": 1, "flips": 1, "first_run_date": "2026-11-01",
                "last_run_date": "2026-11-02",
                "first_failure": {"date": "2026-11-02", "run_id": "2", "node": "win"},
                "last_failure": {"date": "2026-11-02", "run_id": "2", "node": "win"},
                "by_node": {}},
    "nodes": [{"date": "2026-11-02", "run_id": "2", "status": "Failed", "node": "win",
               "detail": {"run_id": "2", "url": "http://x/r", "failed_step": "V3", "reason": "Verify",
                          "crash": False, "build": None, "start_time": None,
                          "failing_step": "Check", "error_details": "boom", "call_stack": "",
                          "notes": []}}],
}


def test_render_formats():
    text = render(STATUS, "text")
    assert "overall: FAILED" in text and "(FLAKY)" in text and "boom" in text
    md = render(STATUS, "md")
    assert md.startswith("# EPOSTESTS-1: Smoke") and "| win | Failed |" in md
    assert json.loads(render(STATUS, "json"))["overall"] == "Failed"
