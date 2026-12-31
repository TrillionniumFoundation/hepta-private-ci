"""Create-only exact copy of the previously observed 43 original files.

No scientific or numerical dependency is imported. Original input files remain
read-only, and no previous job/request is resumed or resubmitted.
"""
import argparse
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cache_contract as fixed
from rog_runtime_common import read_regular, require, write_json_new, write_new


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--run-sha256", required=True)
    args = parser.parse_args()
    started = time.monotonic_ns()
    check = lambda: fixed.check_clock(started, 20)
    run, _ = fixed.read_run(args.run, args.run_sha256, admitted=False)
    fixed.verify_sources(run, check)
    manifest = fixed.frozen_manifest(run)
    require(fixed.ROOT.is_dir() and fixed.ROOT.resolve() == fixed.ROOT, "own explicit staging root")
    fixed.FROZEN.mkdir(mode=0o700, exist_ok=False)
    rows = []
    total = 0
    try:
        for row in manifest["files"]:
            check()
            raw, observed = read_regular(fixed.ORIGINAL_WORK / row["path"], 2 << 20,
                                         expected=row, check=check)
            total += len(raw)
            require(total <= 3 << 20, "frozen copy total bound")
            target = fixed.FROZEN / row["path"]
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            write_new(target, raw)
            read_regular(target, 2 << 20, expected=row, retain=False, check=check)
            rows.append({"path": row["path"], **observed})
        result = {"status": "STAGED_EXACT_ORIGINALS", "files": rows,
                  "readback": fixed.verify_inputs(run, check), "model_forward_calls": 0,
                  "fit_calls": 0, "prior_files_modified": False}
        write_json_new(fixed.ROOT / "STAGING_RECEIPT.json", result)
        print({"status": result["status"], "files": len(rows), "bytes": total})
        return 0
    except BaseException as error:
        write_json_new(fixed.ROOT / "STAGING_FAILURE.json",
                       {"status": "FAILED_NOT_RETRIED", "copied_files": rows,
                        "error_type": type(error).__name__, "error": str(error),
                        "model_forward_calls": 0, "fit_calls": 0})
        raise


if __name__ == "__main__":
    raise SystemExit(main())
