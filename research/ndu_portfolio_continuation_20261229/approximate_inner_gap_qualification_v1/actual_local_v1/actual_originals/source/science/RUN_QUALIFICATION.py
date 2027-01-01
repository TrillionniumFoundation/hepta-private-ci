"""Explicit one-process launch; enclosing transport must bind this file and freeze."""

import argparse
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    root = Path(args.source_root).resolve(strict=True)
    if Path(__file__).resolve() != root / "RUN_QUALIFICATION.py":
        raise ValueError("ENTRY_SOURCE_ROOT")
    if (len(args.freeze_sha256) != 64 or
            any(c not in "0123456789abcdef" for c in args.freeze_sha256)):
        raise ValueError("FREEZE_DIGEST")
    if any(name == r or name.startswith(r + ".") for name in tuple(sys.modules)
           for r in ("approximate_inner_gap_v1", "approximate_inner_gap_qualification_v1")):
        raise ValueError("PRELOADED_SCIENTIFIC_MODULE")
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(root / "science_repo"), str(root / "core_source/science_repo")]
    from approximate_inner_gap_qualification_v1.entry import main as qualify
    qualify(root, args.output, args.freeze_sha256)


if __name__ == "__main__":
    main()
