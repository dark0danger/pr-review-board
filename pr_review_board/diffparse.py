"""Tiny unified diff parser (standard library only)."""
import re
from typing import List

from .state import ChangedFile

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def parse_diff(diff: str) -> List[ChangedFile]:
    files: List[ChangedFile] = []
    current = None
    line_no = 0
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            path = raw[4:].strip()
            if path.startswith("b/"):
                path = path[2:]
            current = ChangedFile(path=path)
            files.append(current)
        elif raw.startswith("--- ") or raw.startswith("diff "):
            continue
        elif current is None:
            continue
        else:
            m = HUNK.match(raw)
            if m:
                line_no = int(m.group(1))
            elif raw.startswith("+"):
                current.added.append((line_no, raw[1:]))
                line_no += 1
            elif raw.startswith("-"):
                current.removed += 1
            else:
                line_no += 1
    return files
