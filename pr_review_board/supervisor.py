"""The supervisor decides which specialist runs next, and when to stop."""
from typing import Optional

from .state import ReviewState

ORDER = ["security", "style", "tests", "summary"]


def supervisor(state: ReviewState) -> Optional[str]:
    """Return the next agent name, or None when the review is finished."""
    for name in ORDER:
        if name not in state.done:
            # no changed files: skip straight to the summary
            if not state.files and name != "summary":
                continue
            state.trace.append(f"supervisor -> {name}")
            return name
    state.trace.append("supervisor -> END")
    return None
