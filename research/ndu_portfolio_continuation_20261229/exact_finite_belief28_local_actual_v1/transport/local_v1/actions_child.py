"""Execute one exact metadata or scientific entry in a minimal environment."""
import argparse
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("metadata", "science"), default="science")
    parser.add_argument("--entry", required=True)
    for name in ("freeze", "freeze-sha256", "output", "draft-sha256", "root-review-sha256"):
        parser.add_argument("--" + name)
    args = parser.parse_args()
    if not Path(args.entry).is_absolute():
        raise ValueError("ABSOLUTE_ENTRY")
    environment = {
        "PATH": str(Path(sys.executable).parent) + ":/usr/bin:/bin",
        "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1",
        "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
    }
    argv = [sys.executable, "-I", "-B", args.entry]
    if args.mode == "metadata":
        if (Path(args.entry).name != "freeze_qualification.py"
                or args.draft_sha256 is None or args.root_review_sha256 is None):
            raise ValueError("EXACT_METADATA_ARGUMENTS")
        argv += ["--draft-sha256", args.draft_sha256,
                 "--root-review-sha256", args.root_review_sha256]
    else:
        if (args.freeze is None or args.output is None or args.freeze_sha256 is None
                or any(not Path(p).is_absolute() for p in (args.freeze, args.output))):
            raise ValueError("ABSOLUTE_SCIENTIFIC_ARGUMENTS")
        argv += ["--source-freeze", args.freeze, "--freeze-sha256", args.freeze_sha256,
                 "--output", args.output]
    os.execve(sys.executable, argv, environment)


if __name__ == "__main__":
    main()
