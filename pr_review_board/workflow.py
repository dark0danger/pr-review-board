"""workflow.py - the LangGraph supervisor graph.

    START -> intake -> supervisor -> security -> supervisor
                    -> style    -> supervisor
                    -> tests    -> supervisor
                    -> summary  -> supervisor -> END

The supervisor is the only node that decides where the flow goes. The
specialists never call each other; they write their report into the shared
state and hand control back to the supervisor.
"""
from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .agents import (
    WORK_ORDER,
    intake_agent,
    security_agent,
    style_agent,
    summary_agent,
    supervisor_agent,
    tests_agent,
)


class ReviewState(TypedDict, total=False):
    """Shared state: every node reads it and returns the keys it changes."""

    diff: str                 # input: the unified diff
    files: list               # parsed by intake
    stats: dict               # parsed by intake
    security_findings: list   # written by the security agent
    style_findings: list      # written by the style agent
    test_findings: list       # written by the tests agent
    summary: str              # written by the summary agent
    decision: str             # APPROVE / COMMENT / REQUEST CHANGES
    next_agent: str           # written by the supervisor
    trace: list               # one line per step
    error: str                # set by any node that fails


NODES = {
    "security_agent": security_agent,
    "style_agent": style_agent,
    "tests_agent": tests_agent,
    "summary_agent": summary_agent,
}


def route_from_supervisor(state: ReviewState):
    """Conditional edge: go where the supervisor pointed, or stop."""
    next_agent = state.get("next_agent") or "FINISH"
    if next_agent == "FINISH":
        return END
    return next_agent


def build_workflow():
    """Create and compile the graph."""
    graph = StateGraph(ReviewState)

    graph.add_node("intake", intake_agent)
    graph.add_node("supervisor", supervisor_agent)

    for name, node in NODES.items():
        graph.add_node(name, node)
        graph.add_edge(name, "supervisor")  # every specialist reports back

    graph.add_edge(START, "intake")
    graph.add_edge("intake", "supervisor")

    graph.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {name: name for name in WORK_ORDER} | {END: END},
    )

    return graph.compile()


def review(diff_text: str) -> dict:
    """Convenience wrapper: run the whole board on one diff."""
    app = build_workflow()
    return app.invoke({"diff": diff_text}, config={"recursion_limit": 25})
