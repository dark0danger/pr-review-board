"""checks.py - the rule sets each specialist applies to the added lines.

A rule is a regular expression plus a severity and a human message. Keeping
them as data means a team can add a rule without touching an agent.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

SEVERITY_ORDER = {"high": 3, "medium": 2, "low": 1}

PY_AND_JS = (".py", ".js", ".jsx", ".ts", ".tsx")
CODE = (
    ".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rb", ".java", ".kt",
    ".php", ".cs", ".c", ".h", ".cpp", ".rs", ".swift", ".scala", ".sh",
)


@dataclass(frozen=True)
class Rule:
    """One check applied to every added line of a matching file type."""

    rule_id: str
    severity: str
    message: str
    pattern: re.Pattern
    extensions: tuple = ()  # empty tuple means "every file"


SECURITY_RULES = (
    Rule(
        "SEC001", "high", "Hardcoded credential in code",
        re.compile(r"(?i)[A-Za-z0-9_]*"
                   r"(password|passwd|pwd|secret|api[_-]?key|apikey|"
                   r"access[_-]?token|auth[_-]?token|client[_-]?secret)"
                   r"\s*[:=]\s*['\"][^'\"\s]{6,}['\"]"),
    ),
    Rule("SEC002", "high", "AWS access key id committed",
         re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    Rule("SEC003", "high", "Private key block committed",
         re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    Rule("SEC004", "high", "eval/exec on untrusted input",
         re.compile(r"\b(eval|exec)\s*\("), PY_AND_JS),
    Rule("SEC005", "high", "Shell command with shell=True",
         re.compile(r"shell\s*=\s*True"), PY_AND_JS),
    Rule("SEC006", "high", "os.system call",
         re.compile(r"\bos\.system\s*\("), (".py",)),
    Rule("SEC007", "medium", "pickle.load on untrusted data",
         re.compile(r"\bpickle\.loads?\s*\("), (".py",)),
    Rule("SEC008", "medium", "yaml.load without a safe Loader",
         re.compile(r"\byaml\.load\s*\((?![^)]*Loader)"), (".py",)),
    Rule("SEC009", "high", "SQL query built with an f-string",
         re.compile(r"(?i)\bf['\"][^'\"]*\b(select|insert|update|delete|drop)\b"), (".py",)),
    Rule("SEC010", "medium", "TLS verification disabled",
         re.compile(r"verify\s*=\s*False")),
)

STYLE_RULES = (
    Rule("STY001", "low", "Line longer than 100 characters",
         re.compile(r"^.{101,}$"), CODE),
    Rule("STY002", "low", "TODO/FIXME left in the change",
         re.compile(r"\b(TODO|FIXME|XXX)\b"), CODE),
    Rule("STY003", "low", "Debug print left in library code",
         re.compile(r"^\s*print\("), (".py",)),
    Rule("STY004", "medium", "Debugger statement left in code",
         re.compile(r"\b(breakpoint\(\)|pdb\.set_trace|import pdb)"), (".py",)),
    Rule("STY005", "medium", "Bare except swallows every error",
         re.compile(r"^\s*except\s*:"), (".py",)),
    Rule("STY006", "medium", "Mutable default argument",
         re.compile(r"def\s+\w+\([^)]*=\s*(\[\]|\{\})"), (".py",)),
    Rule("STY007", "low", "debugger statement in JavaScript",
         re.compile(r"^\s*debugger\s*;?"), (".js", ".jsx", ".ts", ".tsx")),
)

TEST_RULES = (
    Rule("TST003", "medium", "Test skipped instead of fixed",
         re.compile(r"(@pytest\.mark\.skip|@unittest\.skip|"
                    r"\b(xit|it\.skip|describe\.skip|test\.skip)\s*\()"),
         CODE),
    Rule("TST004", "low", "Assertion that can never fail",
         re.compile(r"assert\s+True\b|expect\(\s*true\s*\)"), CODE),
)


def make_finding(agent: str, rule: Rule, path: str, line: int) -> dict:
    """Build the finding dict that travels through the shared state."""
    return {
        "agent": agent,
        "rule": rule.rule_id,
        "severity": rule.severity,
        "file": path,
        "line": line,
        "message": rule.message,
    }


def scan_files(files, rules, agent: str) -> list[dict]:
    """Apply one rule set to every added line of every changed file."""
    findings: list[dict] = []
    for diff_file in files:
        if diff_file.is_deleted:
            continue
        for line in diff_file.added:
            for rule in rules:
                if rule.extensions and not diff_file.path.endswith(rule.extensions):
                    continue
                if rule.pattern.search(line.text):
                    findings.append(
                        make_finding(agent, rule, diff_file.path, line.number)
                    )
    return sort_findings(findings)


def sort_findings(findings: list[dict]) -> list[dict]:
    """Worst first, then by file and line."""
    return sorted(
        findings,
        key=lambda f: (-SEVERITY_ORDER.get(f["severity"], 0), f["file"], f["line"]),
    )


def count_by_severity(findings: list[dict]) -> dict:
    """{'high': n, 'medium': n, 'low': n}"""
    counts = {"high": 0, "medium": 0, "low": 0}
    for finding in findings:
        counts[finding["severity"]] = counts.get(finding["severity"], 0) + 1
    return counts
