"""The loop: supervisor picks an agent, agent writes to shared state, repeat."""
from .agents import security_agent, style_agent, summary_agent, tests_agent
from .diffparse import parse_diff
from .state import ReviewState
from .supervisor import supervisor

SPECIALISTS = {"security": security_agent, "style": style_agent, "tests": tests_agent}
MAX_STEPS = 10


def review_diff(diff: str) -> ReviewState:
    state = ReviewState(diff=diff, files=parse_diff(diff))
    for _ in range(MAX_STEPS):
        nxt = supervisor(state)
        if nxt is None:
            break
        if nxt == "summary":
            state.reports["summary"] = summary_agent(state)
        else:
            found = SPECIALISTS[nxt](state)
            state.findings.extend(found)
            state.reports[nxt] = f"{len(found)} finding(s)"
        state.done.append(nxt)
    return state
