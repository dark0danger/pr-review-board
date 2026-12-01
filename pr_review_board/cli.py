import argparse
import subprocess
import sys

from .llm import polish
from .workflow import review_diff


def main(argv=None):
    p = argparse.ArgumentParser(description="Review a git diff with a board of agents")
    p.add_argument("diff_file", nargs="?", help="diff file, or '-' / omit for stdin")
    p.add_argument("--git", metavar="RANGE", help="run `git diff RANGE` instead, e.g. HEAD~1")
    p.add_argument("--trace", action="store_true", help="show supervisor routing")
    a = p.parse_args(argv)
    if a.git:
        diff = subprocess.run(["git", "diff", a.git], capture_output=True, text=True, check=True).stdout
    elif a.diff_file and a.diff_file != "-":
        diff = open(a.diff_file, encoding="utf-8").read()
    else:
        diff = sys.stdin.read()
    state = review_diff(diff)
    if a.trace:
        print("\n".join(state.trace), "\n")
    print(polish(state.reports["summary"]))
    return 1 if state.verdict == "REQUEST CHANGES" else 0


if __name__ == "__main__":
    sys.exit(main())
