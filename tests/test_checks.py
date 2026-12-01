"""Each specialist's rule set, tested on single lines."""

from pr_review_board.checks import (
    SECURITY_RULES,
    STYLE_RULES,
    TEST_RULES,
    count_by_severity,
    scan_files,
)
from pr_review_board.diff_parser import DiffFile, Line


def findings_for(path, text, rules, agent):
    return scan_files([DiffFile(path=path, added=[Line(1, text)])], rules, agent)


def test_security_catches_hardcoded_password():
    findings = findings_for("app/db.py", 'DB_PASSWORD = "hunter2-prod-2024"', SECURITY_RULES, "security")
    assert [f["rule"] for f in findings] == ["SEC001"]
    assert findings[0]["severity"] == "high"


def test_security_catches_shell_and_eval():
    shell = findings_for("app/db.py", 'subprocess.run(cmd, shell=True)', SECURITY_RULES, "security")
    evaluate = findings_for("app/api.py", "return eval(raw)", SECURITY_RULES, "security")

    assert [f["rule"] for f in shell] == ["SEC005"]
    assert [f["rule"] for f in evaluate] == ["SEC004"]


def test_security_ignores_placeholders_and_safe_code():
    assert findings_for("app/db.py", 'password = os.getenv("DB_PASSWORD")', SECURITY_RULES, "security") == []
    assert findings_for("app/db.py", 'cursor.execute("SELECT 1")', SECURITY_RULES, "security") == []


def test_style_catches_long_line_and_leftovers():
    long_line = "x = '" + "a" * 120 + "'"
    assert [f["rule"] for f in findings_for("app/report.py", long_line, STYLE_RULES, "style")] == ["STY001"]
    assert "STY002" in [f["rule"] for f in findings_for("app/report.py", "x = 1  # TODO: later", STYLE_RULES, "style")]
    assert "STY005" in [f["rule"] for f in findings_for("app/report.py", "    except:", STYLE_RULES, "style")]


def test_test_rules_catch_skipped_tests():
    findings = findings_for("tests/test_api.py", "@pytest.mark.skip(reason='later')", TEST_RULES, "tests")
    assert [f["rule"] for f in findings] == ["TST003"]


def test_count_by_severity():
    findings = [
        {"severity": "high"}, {"severity": "high"}, {"severity": "low"},
    ]
    assert count_by_severity(findings) == {"high": 2, "medium": 0, "low": 1}
