"""Shared state passed between the supervisor and the specialist agents."""
from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class Finding:
    agent: str
    severity: str  # "high", "medium", "low"
    file: str
    line: int
    message: str


@dataclass
class ChangedFile:
    path: str
    added: List[tuple] = field(default_factory=list)  # (line_number, text)
    removed: int = 0


@dataclass
class ReviewState:
    diff: str
    files: List[ChangedFile] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)
    reports: Dict[str, str] = field(default_factory=dict)
    done: List[str] = field(default_factory=list)
    trace: List[str] = field(default_factory=list)
    verdict: str = ""
