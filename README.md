# PR Review Board

A pull-request reviewer built with the **Supervisor** multi-agent pattern on **LangGraph**.

You give it a git diff. A supervisor agent sends the diff to three specialist agents one at a
time (security, style, tests), collects their reports in a shared state, and then a summary agent
turns the reports into one verdict: **APPROVE**, **COMMENT** or **REQUEST CHANGES**.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)
![Framework](https://img.shields.io/badge/Framework-LangGraph%20Supervisor-1C3C3C?style=flat-square)
![Agents](https://img.shields.io/badge/Agents-1%20supervisor%20%2B%204%20specialists-0B7285?style=flat-square)
![API key](https://img.shields.io/badge/API%20key-Not%20required-2F9E44?style=flat-square)
[![CI](https://github.com/dark0danger/pr-review-board/actions/workflows/ci.yml/badge.svg)](https://github.com/dark0danger/pr-review-board/actions/workflows/ci.yml)

## How a review works

```mermaid
flowchart LR
    D["git diff"] --> S{"Supervisor"}
    S -- "1" --> SEC["Security agent<br/>secrets · eval · shell · SQL"]
    S -- "2" --> STY["Style agent<br/>long lines · leftovers · footguns"]
    S -- "3" --> TST["Tests agent<br/>tests included? tests real?"]
    SEC --> S
    STY --> S
    TST --> S
    S -- "4" --> SUM["Summary agent<br/>verdict + findings"]
    SUM --> V["APPROVE / COMMENT /<br/>REQUEST CHANGES"]
```

```
START → intake → supervisor → security → supervisor → style → supervisor
      → tests → supervisor → summary → supervisor → END
```

The **supervisor is the only node that decides where the flow goes**. The specialists never call
each other. Each one reads the shared state, writes its own report into it, and hands control back
to the supervisor. That is the whole pattern: one coordinator, narrow specialists, one synthesis
step.

## The board

| Agent | Reads | Writes | Rules it applies |
|---|---|---|---|
| 🧭 **Supervisor** | the shared state | `next_agent` | Sends the diff to the next specialist that has not reported yet, and stops when every report is in or an agent failed |
| 🔐 **Security** | added lines | `security_findings` | Hardcoded credentials, AWS keys, private keys, `eval`/`exec`, `shell=True`, `os.system`, `pickle.load`, unsafe `yaml.load`, SQL built with f-strings, disabled TLS verification |
| 🎨 **Style** | added lines | `style_findings` | Lines over 100 characters, `TODO`/`FIXME`, leftover `print`, `breakpoint()`/`pdb`, bare `except:`, mutable default arguments, `debugger` |
| 🧪 **Tests** | changed file paths | `test_findings` | Source changed with no test file in the same diff, skipped tests, assertions that can never fail |
| 🧑‍⚖️ **Summary** | all three reports | `summary`, `decision` | Counts by severity, picks the verdict, lists the blocking findings |

## Verdict rules

| Worst finding in the diff | Verdict | CLI exit code |
|---|---|---|
| any `high` | **REQUEST CHANGES** | 1 |
| any `medium` | **COMMENT** | 0 (1 with `--fail-on medium`) |
| only `low`, or nothing | **APPROVE** | 0 |

The verdict is decided by those rules, never by the model, so the same diff always gets the same
verdict.

## Quick start

```bash
git clone https://github.com/dark0danger/pr-review-board.git
cd pr-review-board

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Review the two examples that ship with the repo:

```bash
python -m pr_review_board examples/risky.diff --trace     # REQUEST CHANGES, exit code 1
python -m pr_review_board examples/clean.diff             # APPROVE, exit code 0
```

Review a real change:

```bash
git diff main | python -m pr_review_board - --trace
git show HEAD~1 --format= | python -m pr_review_board -
```

Machine-readable output for CI:

```bash
python -m pr_review_board examples/risky.diff --json
```

### Web UI

```bash
streamlit run app.py
```

Paste a diff, press **Review**, and watch each agent report in as the supervisor routes the work.

## Sample output

```
$ python -m pr_review_board examples/risky.diff --trace

Trace:
  intake: 3 files, +31/-3 lines
  supervisor -> security_agent
  security: 5 finding(s)
  supervisor -> style_agent
  style: 4 finding(s)
  supervisor -> tests_agent
  tests: 3 source file(s), no tests, 1 finding(s)
  supervisor -> summary_agent
  summary: REQUEST CHANGES
  supervisor -> FINISH

# PR Review Board

**Verdict: REQUEST CHANGES**

Reviewed 3 file(s) (+31/-3). Found 5 high, 2 medium and 3 low finding(s). Blocking issues: SEC004 in app/api.py, SEC001 in app/db.py, SEC009 in app/db.py.

- Files: 3 (source 3, tests 0)
- Lines: +31 / -3
- Findings: 5 high, 2 medium, 3 low

| Severity | Rule | Location | Note |
| --- | --- | --- | --- |
| high | SEC004 | `app/api.py:5` | eval/exec on untrusted input |
| high | SEC001 | `app/db.py:6` | Hardcoded credential in code |
| high | SEC009 | `app/db.py:15` | SQL query built with an f-string |
| high | SEC006 | `app/db.py:21` | os.system call |
| high | SEC005 | `app/db.py:22` | Shell command with shell=True |
| medium | TST001 | `app/db.py` | Source code changed in 3 file(s) with no test file in the same change |
| medium | STY005 | `app/report.py:8` | Bare except swallows every error |
| low | STY001 | `app/report.py:4` | Line longer than 100 characters |
| low | STY002 | `app/report.py:4` | TODO/FIXME left in the change |
| low | STY003 | `app/report.py:5` | Debug print left in library code |
```

## Project structure

| File | Purpose |
|---|---|
| `pr_review_board/workflow.py` | Shared state + the LangGraph `StateGraph` (the supervisor wiring) |
| `pr_review_board/agents.py` | The supervisor and the four specialists, each a plain function |
| `pr_review_board/checks.py` | The rule sets the specialists apply, as data |
| `pr_review_board/diff_parser.py` | Turns a unified diff into files, added lines and line numbers |
| `pr_review_board/config.py` | Environment settings and the optional LLM |
| `pr_review_board/cli.py` | `python -m pr_review_board` |
| `app.py` | Streamlit front end |
| `examples/` | One diff that should be blocked, one that should pass |
| `tests/` | 17 pytest tests: parser, rules, supervisor routing, whole graph |

## Shared state

```python
class ReviewState(TypedDict, total=False):
    diff: str                 # input
    files: list               # parsed by intake
    stats: dict
    security_findings: list   # written by the security agent
    style_findings: list      # written by the style agent
    test_findings: list       # written by the tests agent
    summary: str              # written by the summary agent
    decision: str             # APPROVE / COMMENT / REQUEST CHANGES
    next_agent: str           # written by the supervisor
    trace: list               # one line per step
    error: str
```

Every node returns only the keys it changes. The supervisor reads which reports already exist and
picks the next one, which is why the flow is easy to extend: add a specialist to `WORK_ORDER` and
the supervisor routes to it.

## Optional LLM

The board runs with **no API key**: every rule is deterministic. If you want the summary paragraph
rewritten in nicer prose, copy `.env.example` to `.env` and set `OPENAI_API_KEY` (or
`LLM_PROVIDER=groq` with `GROQ_API_KEY`). The LLM only rewrites the sentence; the verdict stays
rule-based, and if the call fails the deterministic summary is used.

## Tests

```bash
pytest -q
```

GitHub Actions runs the suite on Python 3.10 and 3.12, then reviews both example diffs.

## Notes and limits

- The rules are regex heuristics, not a parser or a security scanner. They are meant to catch
  obvious mistakes early, not to replace a human review.
- The agents look at added lines only; they do not run the code or the tests.
- `--fail-on high` (the default) makes the CLI usable as a pre-commit or CI gate.
