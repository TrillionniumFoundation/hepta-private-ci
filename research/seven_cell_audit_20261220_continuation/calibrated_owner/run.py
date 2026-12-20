"""Separate processes and caller-supplied pins for every admission stage."""

import argparse
import json
from pathlib import Path

from admit import admit
from cold import cold
from evaluate import evaluate
from prepare import prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "evaluate", "admit", "cold"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("fixture", "fixture-hold", "import"))
    parser.add_argument("--study", type=Path)
    parser.add_argument("--original-tree", type=Path)
    parser.add_argument("--index-sha256")
    parser.add_argument("--evaluation-sha256")
    parser.add_argument("--admission-sha256")
    args = parser.parse_args()
    if args.stage == "prepare":
        if args.mode is None or (
            args.mode == "import" and (args.study is None or args.original_tree is None)
        ):
            parser.error(
                "prepare requires a mode; import additionally requires the original study and frozen source tree"
            )
        result = prepare(args.output, args.mode, args.study, args.original_tree)
    else:
        if args.index_sha256 is None:
            parser.error(
                "this stage requires an externally recorded candidate index SHA256"
            )
        if args.stage == "evaluate":
            result = evaluate(args.output, args.index_sha256)
        elif args.stage == "admit":
            if args.evaluation_sha256 is None:
                parser.error(
                    "admit requires the independently recorded evaluation SHA256"
                )
            result = admit(args.output, args.index_sha256, args.evaluation_sha256)
        else:
            if args.admission_sha256 is None:
                parser.error("cold requires the externally recorded admission SHA256")
            result = cold(args.output, args.index_sha256, args.admission_sha256)
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
