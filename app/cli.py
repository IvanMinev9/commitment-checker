"""Run the check on one transcript file and print the verified result.

    python -m app.cli samples/transcript_A.txt
    python -m app.cli samples/transcript_A.txt --json
"""

import argparse
import sys
from pathlib import Path

from app.check import run_check
from app.extract import ExtractionError, backend_name, model_name
from app.models import CheckResult


def render(result: CheckResult) -> str:
    total = len(result.commitments)
    lines = [
        f"{result.meeting} — {result.date}",
        f"{result.complete_count} of {total} commitments complete"
        f"   ({result.seconds:.1f} s, {backend_name()}, {model_name()})",
        "",
    ]
    for i, c in enumerate(result.commitments, 1):
        status = "COMPLETE" if c.complete else "INCOMPLETE"
        if not c.verified:
            status = "UNVERIFIED"
        lines.append(f"{i}. [{status}] {c.result}")
        lines.append(f"   Owner:  {c.owner or 'MISSING'}")
        lines.append(f"   Review: {c.review or 'MISSING'}")
        for p in c.problems:
            lines.append(f"   ! {p}")
        for f in c.flags:
            lines.append(f"   ? {f}")
        said = f" ({c.said_at}, {c.said_by})" if c.said_at else ""
        lines.append(f'   "{c.quote}"{said}')
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Find the commitments in a meeting transcript.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--json", action="store_true", help="print the raw JSON result")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to a legacy code page

    try:
        result = run_check(args.file.read_text(encoding="utf-8"))
    except ExtractionError as e:
        print(f"Check failed: {e}", file=sys.stderr)
        return 1

    print(result.model_dump_json(indent=2) if args.json else render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
