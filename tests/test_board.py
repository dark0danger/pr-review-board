from pathlib import Path

from pr_review_board import review_diff
from pr_review_board.cli import main
from pr_review_board.diffparse import parse_diff

EX = Path(__file__).resolve().parent.parent / "examples"


def test_parse_line_numbers():
    files = parse_diff((EX / "risky.diff").read_text())
    assert files[0].path == "app/db.py"
    assert files[0].added[0][0] == 2


def test_risky_diff_requests_changes():
    s = review_diff((EX / "risky.diff").read_text())
    assert s.verdict == "REQUEST CHANGES"
    msgs = " ".join(f.message for f in s.findings)
    assert "hardcoded secret" in msgs and "eval()" in msgs and "SQL" in msgs
    assert {"security", "style", "tests"} <= {f.agent for f in s.findings}


def test_clean_diff_approves():
    s = review_diff((EX / "clean.diff").read_text())
    assert s.verdict == "APPROVE" and not s.findings


def test_supervisor_routes_all_agents_in_order():
    s = review_diff((EX / "clean.diff").read_text())
    assert s.trace == ["supervisor -> security", "supervisor -> style", "supervisor -> tests",
                       "supervisor -> summary", "supervisor -> END"]


def test_empty_diff_skips_to_summary():
    s = review_diff("")
    assert s.trace[0] == "supervisor -> summary" and s.verdict == "APPROVE"


def test_cli_exit_codes(capsys):
    assert main([str(EX / "risky.diff")]) == 1
    assert "REQUEST CHANGES" in capsys.readouterr().out
    assert main([str(EX / "clean.diff")]) == 0
