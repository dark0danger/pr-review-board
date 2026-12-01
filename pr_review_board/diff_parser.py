"""diff_parser.py - turn a unified diff into a list of changed files.

Only what the board needs: the file path, the added and removed lines with
their line numbers in the new file, and whether the file is new or deleted.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

HUNK_RE = re.compile(
    r"^@@ -(?P<old_start>\d+)(?:,(?P<old_len>\d+))? "
    r"\+(?P<new_start>\d+)(?:,(?P<new_len>\d+))? @@"
)

SOURCE_EXTENSIONS = (
    ".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rb", ".java", ".kt",
    ".php", ".cs", ".c", ".h", ".cpp", ".rs", ".swift", ".scala", ".sh",
)

TEST_MARKERS = (
    "test_", "_test.", ".test.", ".spec.", "/tests/", "/test/",
    "tests/", "spec/",
)


@dataclass
class Line:
    """One added or removed line."""

    number: int  # line number in the new file (0 for removed lines)
    text: str


@dataclass
class DiffFile:
    """One file inside a unified diff."""

    path: str
    added: list[Line] = field(default_factory=list)
    removed: list[Line] = field(default_factory=list)
    is_new: bool = False
    is_deleted: bool = False

    @property
    def is_test(self) -> bool:
        return is_test_path(self.path)

    @property
    def is_source(self) -> bool:
        return self.path.endswith(SOURCE_EXTENSIONS) and not self.is_test


def is_test_path(path: str) -> bool:
    """True when a path looks like a test file."""
    lowered = "/" + path.lower().lstrip("./")
    return any(marker in lowered for marker in TEST_MARKERS)


def _clean_path(raw: str) -> str:
    """Strip the a/ or b/ prefix and any trailing timestamp."""
    path = raw.strip().split("\t")[0].strip()
    if path.startswith(("a/", "b/")):
        path = path[2:]
    return path


def _path_from_header(header: str) -> str:
    """Best effort path from a 'diff --git a/x b/x' line."""
    parts = header.split(" b/", 1)
    if len(parts) == 2:
        return parts[1].strip()
    return header.split()[-1]


def parse_diff(text: str) -> list[DiffFile]:
    """Parse unified diff text into DiffFile objects."""
    files: list[DiffFile] = []
    current: DiffFile | None = None
    new_line = 0
    in_hunk = False

    for raw in (text or "").splitlines():
        if raw.startswith("diff --git "):
            current = DiffFile(path=_path_from_header(raw))
            files.append(current)
            in_hunk = False
            continue

        if current is None:
            continue

        if raw.startswith("new file mode"):
            current.is_new = True
            continue
        if raw.startswith("deleted file mode"):
            current.is_deleted = True
            continue
        if raw.startswith("rename to "):
            current.path = _clean_path(raw[len("rename to "):])
            continue
        if raw.startswith("--- "):
            if raw[4:].strip() == "/dev/null":
                current.is_new = True
            continue
        if raw.startswith("+++ "):
            target = raw[4:].strip()
            if target == "/dev/null":
                current.is_deleted = True
            else:
                current.path = _clean_path(target)
            continue

        match = HUNK_RE.match(raw)
        if match:
            new_line = int(match.group("new_start"))
            in_hunk = True
            continue

        if not in_hunk:
            continue

        if raw.startswith("+"):
            current.added.append(Line(new_line, raw[1:]))
            new_line += 1
        elif raw.startswith("-"):
            current.removed.append(Line(0, raw[1:]))
        elif raw.startswith(" "):
            new_line += 1
        # "\ No newline at end of file" and anything else: ignore


    return files


def diff_stats(files: list[DiffFile]) -> dict:
    """Small summary the report shows at the top."""
    return {
        "files_changed": len(files),
        "additions": sum(len(f.added) for f in files),
        "deletions": sum(len(f.removed) for f in files),
        "new_files": sum(1 for f in files if f.is_new),
        "deleted_files": sum(1 for f in files if f.is_deleted),
        "source_files": sum(1 for f in files if f.is_source),
        "test_files": sum(1 for f in files if f.is_test),
    }
