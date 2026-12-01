# PR Review Board

A multi-agent code reviewer. Give it a git diff and a **Supervisor** routes it through three specialist agents, then a summary agent writes the verdict.

It uses the same supervisor pattern as the Session 8 examples (Roast My Idea, Echo Research Assistant): one agent in charge, specialists that never talk to each other, one shared state. The idea is different: reviewing code instead of ideas or research topics. It runs with the standard library only, so it works with no API key and no internet.

```
              ┌────────────┐
   diff ────▶ │ Supervisor │ ───▶ verdict + findings
              └─────┬──────┘
      ┌─────────────┼─────────────┐
      ▼             ▼             ▼
 Security       Style          Tests
 (secrets,      (long lines,   (code changed
 eval, SQLi)    TODOs, print)  without tests)
```

| Agent | Job |
|---|---|
| Supervisor | Picks the next agent from the shared state, skips work when the diff is empty, stops when done |
| Security | Hardcoded secrets, eval/exec, shell=True, pickle, string-built SQL |
| Style | Long lines, trailing whitespace, TODO/FIXME, leftover debug prints |
| Tests | Code files changed with no test file touched |
| Summary | Verdict: APPROVE, COMMENT or REQUEST CHANGES, plus sorted findings |

## Run

```bash
python -m pr_review_board examples/risky.diff --trace
git diff HEAD~1 | python -m pr_review_board
python -m pr_review_board --git main
```

Exit code is 1 on REQUEST CHANGES, so it can gate CI.

Optional: set `OPENAI_API_KEY` (and `OPENAI_BASE_URL`, `OPENAI_MODEL`) to have an LLM rewrite the summary as a friendly PR comment. Without a key the rule-based summary is used.

## Test

```bash
pip install pytest
pytest -q
```

## Structure

| File | Purpose |
|---|---|
| `state.py` | Shared state dataclasses |
| `diffparse.py` | Unified diff parser |
| `agents.py` | The specialist agents and the summary agent |
| `supervisor.py` | Routing logic |
| `workflow.py` | The supervisor loop |
| `llm.py` | Optional LLM polish |
| `cli.py` | Command line |
