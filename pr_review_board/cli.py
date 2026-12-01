"""cli.py - review a diff from the terminal.

    python -m pr_review_board examples/risky.diff --trace
    git diff main | python -m pr_review_board - --json
"""
from __future__ import annotations

import argparse
import sys

from .agents import dumps_payload, render_report
from .workflow import build_workflow


def read_diff(path: str) -> str:
    """Read the diff from a file, or from stdin when path is '-'."""
    if path == "-":
        return sys.stdin.read()
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pr_review_board",
        description="Run the PR Review Board (supervisor + 4 specialists) on a unified diff.",
    )
    parser.add_argument("diff", help="path to a unified diff file, or - for stdin")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    parser.add_argument("--trace", action="store_true", help="print every supervisor decision")
    parser.add_argument(
        "--fail-on",
        choices=("high", "medium", "none"),
        default="high",
        help="exit 1 at this severity or worse (default: high)",
    )
    args = parser.parse_args(argv)

    try:
        diff_text = read_diff(args.diff)
    except OSError as error:
        print(f"Could not read {args.diff}: {error}", file=sys.stderr)
        return 2

    state = build_workflow().invoke({"diff": diff_text}, config={"recursion_limit": 25})

    if state.get("error"):
        print(state["error"], file=sys.stderr)
        return 2

    print(dumps_payload(state) if args.json else render_report(state))

    if args.trace:
        print("\nTrace:", file=sys.stderr)
        for step in state.get("trace", []):
            print(f"  {step}", file=sys.stderr)

    decision = state.get("decision")
    if args.fail_on == "high" and decision == "REQUEST CHANGES":
        return 1
    if args.fail_on == "medium" and decision in ("REQUEST CHANGES", "COMMENT"):
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
