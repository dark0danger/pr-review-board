"""The graph end to end: supervisor routing and the verdict."""

import pathlib

from pr_review_board.agents import decide, supervisor_agent
from pr_review_board.workflow import WORK_ORDER, build_workflow, review

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_supervisor_routes_in_order():
    assert supervisor_agent({})["next_agent"] == "security_agent"
    assert supervisor_agent({"security_findings": []})["next_agent"] == "style_agent"
    assert supervisor_agent({"security_findings": [], "style_findings": []})["next_agent"] == "tests_agent"
    assert supervisor_agent(
        {"security_findings": [], "style_findings": [], "test_findings": []}
    )["next_agent"] == "summary_agent"
    assert supervisor_agent(
        {"security_findings": [], "style_findings": [], "test_findings": [], "decision": "APPROVE"}
    )["next_agent"] == "FINISH"


def test_supervisor_stops_on_error():
    assert supervisor_agent({"error": "boom"})["next_agent"] == "FINISH"


def test_decide_uses_the_worst_severity():
    assert decide([]) == "APPROVE"
    assert decide([{"severity": "low"}]) == "APPROVE"
    assert decide([{"severity": "medium"}]) == "COMMENT"
    assert decide([{"severity": "medium"}, {"severity": "high"}]) == "REQUEST CHANGES"


def test_risky_example_is_blocked():
    state = review((ROOT / "examples" / "risky.diff").read_text())

    assert state["decision"] == "REQUEST CHANGES"
    rules = {finding["rule"] for finding in state["security_findings"]}
    assert {"SEC001", "SEC004", "SEC005", "SEC006", "SEC009"} <= rules
    assert any(f["rule"] == "TST001" for f in state["test_findings"])


def test_every_specialist_runs_through_the_supervisor():
    state = review((ROOT / "examples" / "risky.diff").read_text())
    decisions = [line for line in state["trace"] if line.startswith("supervisor ->")]

    assert decisions == [f"supervisor -> {name}" for name in WORK_ORDER] + ["supervisor -> FINISH"]


def test_clean_example_is_approved():
    state = review((ROOT / "examples" / "clean.diff").read_text())

    assert state["decision"] == "APPROVE"
    assert state["security_findings"] == []
    assert state["test_findings"] == []


def test_workflow_compiles_and_reports_empty_diff():
    app = build_workflow()
    state = app.invoke({"diff": ""})

    assert "No files found" in state["error"]
