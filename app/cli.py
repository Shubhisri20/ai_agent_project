"""Command-line entry point for the reference checker."""

import argparse
from collections import Counter
import json
from pathlib import Path

from app.services.checker import check_answer

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    ref_group = parser.add_mutually_exclusive_group(required=True)
    ref_group.add_argument("--reference", help="Reference text")
    ref_group.add_argument("--reference-file", type=Path, help="UTF-8 reference file")
    answer_group = parser.add_mutually_exclusive_group(required=True)
    answer_group.add_argument("--answer", help="AI answer text")
    answer_group.add_argument("--answer-file", type=Path, help="UTF-8 answer file")
    args = parser.parse_args()
    try:
        reference = (args.reference_file.read_text(encoding="utf-8-sig")
                     if args.reference_file else args.reference)
        answer = (args.answer_file.read_text(encoding="utf-8-sig")
                  if args.answer_file else args.answer)
        claims = check_answer(reference, answer)
    except (OSError, UnicodeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({"claims": claims,
                      "summary": dict(Counter(c["verdict"] for c in claims))}, indent=2))


if __name__ == "__main__":
    main()
