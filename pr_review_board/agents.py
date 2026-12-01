"""Specialist agents. Each one reads the shared state and returns findings.

They are rule based, so the board works offline with no API key.
An optional LLM can polish the final summary (see llm.py).
"""
import re
from typing import List

from .state import Finding, ReviewState

SECRET_PATTERNS = [
    (re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"][^'\"]{6,}['\"]"),
     "Possible hardcoded secret"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "Looks like an AWS access key"),
    (re.compile(r"-----BEGIN (RSA |EC )?PRIVATE KEY-----"), "Private key committed"),
]
DANGEROUS = [
    (re.compile(r"\beval\s*\("), "eval() runs arbitrary code"),
    (re.compile(r"\bexec\s*\("), "exec() runs arbitrary code"),
    (re.compile(r"shell\s*=\s*True"), "subprocess with shell=True risks command injection"),
    (re.compile(r"pickle\.loads?\("), "pickle on untrusted data is unsafe"),
    (re.compile(r"(?i)execute\(\s*f?['\"].*(%s|\{).*['\"]"), "SQL built from strings, use parameters"),
]


def security_agent(state: ReviewState) -> List[Finding]:
    out = []
    for f in state.files:
        for no, text in f.added:
            for pat, msg in SECRET_PATTERNS:
                if pat.search(text):
                    out.append(Finding("security", "high", f.path, no, msg))
            for pat, msg in DANGEROUS:
                if pat.search(text):
                    out.append(Finding("security", "high", f.path, no, msg))
    return out


def style_agent(state: ReviewState) -> List[Finding]:
    out = []
    for f in state.files:
        for no, text in f.added:
            if len(text) > 100:
                out.append(Finding("style", "low", f.path, no, f"Line is {len(text)} chars, keep under 100"))
            if text != text.rstrip():
                out.append(Finding("style", "low", f.path, no, "Trailing whitespace"))
            if re.search(r"\b(TODO|FIXME|XXX)\b", text):
                out.append(Finding("style", "low", f.path, no, "Unresolved TODO/FIXME"))
            if re.search(r"^\s*print\(", text) and f.path.endswith(".py") and "test" not in f.path:
                out.append(Finding("style", "medium", f.path, no, "Debug print left in code"))
    return out


def tests_agent(state: ReviewState) -> List[Finding]:
    out = []
    code = [f for f in state.files if f.path.endswith(".py") and "test" not in f.path.lower()
            and f.path != "conftest.py"]
    tests = [f for f in state.files if "test" in f.path.lower()]
    new_defs = sum(1 for f in code for _, t in f.added if re.match(r"\s*def [a-zA-Z]", t))
    if code and not tests:
        out.append(Finding("tests", "medium", code[0].path, code[0].added[0][0] if code[0].added else 0,
                           f"{len(code)} code file(s) changed and no test file touched"))
    elif new_defs >= 5 and sum(len(t.added) for t in tests) < new_defs:
        out.append(Finding("tests", "low", tests[0].path, 0,
                           f"{new_defs} new functions but few new test lines"))
    return out


def summary_agent(state: ReviewState) -> str:
    high = [f for f in state.findings if f.severity == "high"]
    med = [f for f in state.findings if f.severity == "medium"]
    low = [f for f in state.findings if f.severity == "low"]
    if high:
        verdict = "REQUEST CHANGES"
    elif med:
        verdict = "COMMENT"
    else:
        verdict = "APPROVE"
    lines = [f"Verdict: {verdict}",
             f"Files: {len(state.files)} | high: {len(high)} medium: {len(med)} low: {len(low)}"]
    for f in sorted(state.findings, key=lambda x: {"high": 0, "medium": 1, "low": 2}[x.severity]):
        lines.append(f"- [{f.severity}] ({f.agent}) {f.file}:{f.line} {f.message}")
    state.verdict = verdict
    return "\n".join(lines)
