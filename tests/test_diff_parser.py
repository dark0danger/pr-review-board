"""The diff parser is the only part that has to understand git output."""

import pathlib

from pr_review_board.diff_parser import diff_stats, is_test_path, parse_diff

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_parses_files_and_line_numbers():
    diff = """diff --git a/app/db.py b/app/db.py
--- a/app/db.py
+++ b/app/db.py
@@ -1,3 +1,4 @@
 import os
+TOKEN = "abc123"
 
 def connect(path):
"""
    files = parse_diff(diff)

    assert len(files) == 1
    assert files[0].path == "app/db.py"
    assert [(line.number, line.text) for line in files[0].added] == [(2, 'TOKEN = "abc123"')]


def test_detects_new_and_deleted_files():
    diff = """diff --git a/app/api.py b/app/api.py
new file mode 100644
--- /dev/null
+++ b/app/api.py
@@ -0,0 +1 @@
+print("hi")
diff --git a/old.py b/old.py
deleted file mode 100644
--- a/old.py
+++ /dev/null
@@ -1 +0,0 @@
-print("bye")
"""
    files = parse_diff(diff)

    assert files[0].path == "app/api.py" and files[0].is_new
    assert files[1].path == "old.py" and files[1].is_deleted


def test_stats_and_test_detection():
    files = parse_diff((ROOT / "examples" / "clean.diff").read_text())
    stats = diff_stats(files)

    assert stats["files_changed"] == 2
    assert stats["source_files"] == 1
    assert stats["test_files"] == 1
    assert is_test_path("tests/test_pricing.py")
    assert not is_test_path("app/pricing.py")


def test_empty_diff_is_empty_list():
    assert parse_diff("") == []
