"""agents.py - the board: one supervisor and four specialist agents.

Every agent is a plain function. It receives the shared state and returns a
dict with only the keys it wants to update, which is the shape LangGraph
expects from a node.
"""
from __future__ import annotations

import json

from .checks import (
    SECURITY_RULES,
    STYLE_RULES,
    TEST_RULES,
    count_by_severity,
    scan_files,
    sort_findings,
)
from .config import get_llm
from .diff_parser import diff_stats, parse_diff

DECISIONS = ("APPROVE", "COMMENT", "REQUEST CHANGES")


def _with_trace(state: dict, message: str) -> list[str]:
    """Append one line to the run trace without mutating the old list."""
    return list(state.get("trace", [])) + [message]


# ---------------------------------------------------------------------------
# INTAKE: read the diff once, so every specialist works from the same data
# ---------------------------------------------------------------------------
def intake_agent(state):
    """Parse the raw diff into files and stats."""
    try:
        files = parse_diff(state.get("diff", ""))
    except Exception as error:  # pragma: no cover - parser is defensive
        return {"error": f"Intake failed: {error}", "trace": _with_trace(state, "intake failed")}

    if not files:
        return {
            "files": [],
            "stats": diff_stats([]),
            "error": "No files found in the diff. Pass a unified diff (git diff / git show).",
            "trace": _with_trace(state, "intake: empty diff"),
        }

    stats = diff_stats(files)
    return {
        "files": files,
        "stats": stats,
        "trace": _with_trace(
            state,
            f"intake: {stats['files_changed']} files, "
            f"+{stats['additions']}/-{stats['deletions']} lines",
        ),
    }


# ---------------------------------------------------------------------------
# SPECIALIST 1: Security
# ---------------------------------------------------------------------------
def security_agent(state):
    """Secrets, injection, unsafe shell and deserialization."""
    findings = scan_files(state.get("files", []), SECURITY_RULES, agent="security")
    return {
        "security_findings": findings,
        "trace": _with_trace(state, f"security: {len(findings)} finding(s)"),
    }


# ---------------------------------------------------------------------------
# SPECIALIST 2: Style
# ---------------------------------------------------------------------------
def style_agent(state):
    """Readability, leftovers and Python footguns."""
    findings = scan_files(state.get("files", []), STYLE_RULES, agent="style")
    return {
        "style_findings": findings,
        "trace": _with_trace(state, f"style: {len(findings)} finding(s)"),
    }


# ---------------------------------------------------------------------------
# SPECIALIST 3: Tests
# ---------------------------------------------------------------------------
def tests_agent(state):
    """Does this change come with tests, and are those tests real?"""
    files = state.get("files", [])
    findings = scan_files(files, TEST_RULES, agent="tests")

    source_files = [f.path for f in files if f.is_source and not f.is_deleted]
    test_files = [f.path for f in files if f.is_test and not f.is_deleted]

    if source_files and not test_files:
        findings.append({
            "agent": "tests",
            "rule": "TST001",
            "severity": "medium",
            "file": source_files[0],
            "line": 0,
            "message": (
                f"Source code changed in {len(source_files)} file(s) with no test "
                "file in the same change"
            ),
        })
        note = f"{len(source_files)} source file(s), no tests"
    elif test_files:
        note = f"{len(test_files)} test file(s) included"
    else:
        note = "no source files in this change"

    findings = sort_findings(findings)
    return {
        "test_findings": findings,
        "trace": _with_trace(state, f"tests: {note}, {len(findings)} finding(s)"),
    }


# ---------------------------------------------------------------------------
# SPECIALIST 4: Summary - the synthesis step
# ---------------------------------------------------------------------------
def decide(all_findings: list[dict]) -> str:
    """The board's rule: one high finding blocks the change."""
    severities = {f["severity"] for f in all_findings}
    if "high" in severities:
        return "REQUEST CHANGES"
    if "medium" in severities:
        return "COMMENT"
    return "APPROVE"


def all_findings(state: dict) -> list[dict]:
    """Every finding from every specialist, worst first."""
    findings: list[dict] = []
    for key in ("security_findings", "style_findings", "test_findings"):
        findings.extend(state.get(key, []))
    return sort_findings(findings)


def _deterministic_summary(state: dict, findings: list[dict], decision: str) -> str:
    stats = state.get("stats", {})
    counts = count_by_severity(findings)
    head = (
        f"Reviewed {stats.get('files_changed', 0)} file(s) "
        f"(+{stats.get('additions', 0)}/-{stats.get('deletions', 0)}). "
        f"Found {counts['high']} high, {counts['medium']} medium and "
        f"{counts['low']} low finding(s)."
    )
    if decision == "APPROVE":
        return head + " Nothing blocks this change."
    if decision == "COMMENT":
        return head + " Nothing blocking, but the notes below are worth a pass before merge."
    worst = [f for f in findings if f["severity"] == "high"]
    names = ", ".join(f"{f['rule']} in {f['file']}" for f in worst[:3])
    return head + f" Blocking issues: {names}."


def summary_agent(state):
    """Write the paragraph and the verdict."""
    findings = all_findings(state)
    decision = decide(findings)
    summary = _deterministic_summary(state, findings, decision)

    llm = get_llm()
    if llm is not None:
        try:
            prompt = (
                "Rewrite this code review summary in two short sentences for a pull "
                "request. Keep every number and every rule id exactly as given. "
                "Do not invent findings.\n\n" + summary
            )
            summary = llm.invoke(prompt).content.strip() or summary
        except Exception:
            pass  # the deterministic summary is always good enough

    return {
        "summary": summary,
        "decision": decision,
        "trace": _with_trace(state, f"summary: {decision}"),
    }


# ---------------------------------------------------------------------------
# SUPERVISOR: reads the shared state and picks the next specialist
# ---------------------------------------------------------------------------
WORK_ORDER = ("security_agent", "style_agent", "tests_agent", "summary_agent")


def supervisor_agent(state):
    """Decide who runs next, or stop.

    The supervisor never does the work itself. It looks at which reports are
    already in the shared state and sends the diff to the next specialist.
    """
    if state.get("error"):
        next_agent = "FINISH"
    elif "security_findings" not in state:
        next_agent = "security_agent"
    elif "style_findings" not in state:
        next_agent = "style_agent"
    elif "test_findings" not in state:
        next_agent = "tests_agent"
    elif not state.get("decision"):
        next_agent = "summary_agent"
    else:
        next_agent = "FINISH"

    return {
        "next_agent": next_agent,
        "trace": _with_trace(state, f"supervisor -> {next_agent}"),
    }


# ---------------------------------------------------------------------------
# Rendering helpers (the CLI and the Streamlit app share them)
# ---------------------------------------------------------------------------
def render_report(state: dict) -> str:
    """The review as Markdown."""
    stats = state.get("stats", {})
    findings = all_findings(state)
    counts = count_by_severity(findings)
    lines = [
        "# PR Review Board",
        "",
        f"**Verdict: {state.get('decision', 'UNKNOWN')}**",
        "",
        state.get("summary", ""),
        "",
        f"- Files: {stats.get('files_changed', 0)} "
        f"(source {stats.get('source_files', 0)}, tests {stats.get('test_files', 0)})",
        f"- Lines: +{stats.get('additions', 0)} / -{stats.get('deletions', 0)}",
        f"- Findings: {counts['high']} high, {counts['medium']} medium, {counts['low']} low",
        "",
    ]
    if not findings:
        lines.append("No findings. Nice change.")
        return "\n".join(lines)

    lines.append("| Severity | Rule | Location | Note |")
    lines.append("| --- | --- | --- | --- |")
    for finding in findings:
        location = finding["file"]
        if finding["line"]:
            location += f":{finding['line']}"
        lines.append(
            f"| {finding['severity']} | {finding['rule']} | `{location}` | {finding['message']} |"
        )
    return "\n".join(lines)


def report_payload(state: dict) -> dict:
    """The review as plain JSON-serialisable data."""
    return {
        "decision": state.get("decision"),
        "summary": state.get("summary", ""),
        "stats": state.get("stats", {}),
        "counts": count_by_severity(all_findings(state)),
        "findings": all_findings(state),
        "trace": state.get("trace", []),
        "error": state.get("error"),
    }


def dumps_payload(state: dict) -> str:
    """JSON text for the CLI."""
    return json.dumps(report_payload(state), indent=2)
