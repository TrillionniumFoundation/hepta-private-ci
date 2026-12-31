"""Metadata-only actual-freeze assembly after root review; no private input reads or Arena."""
import argparse
import json
import os
from pathlib import Path
import sys
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from handle_actual_common import require, read_bytes, identity, strict_json, scan, canonical
from handle_actual_contract import ACTUAL_FREEZE_SCHEMA, REVIEW_FREEZE_SCHEMA
from handle_actual_freeze import PLANNED, validate_freeze, validate_new_evidence


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-review", required=True, type=Path)
    parser.add_argument("--source-review-sha256", required=True)
    parser.add_argument("--qualification-dir", required=True, type=Path)
    parser.add_argument("--root-review", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    reads = {}
    raw = read_bytes(args.source_review, 1048576, reads, "source_review")
    require(identity(raw)["sha256"] == args.source_review_sha256, "source review SHA")
    source = strict_json(raw)
    require(source["schema"] == REVIEW_FREEZE_SCHEMA and source["status"] == "prepared_not_executed",
            "source review snapshot")
    files = dict(source["files"])
    docs = {"SOURCE_REVIEW_MANIFEST_V1.json": source}
    paths = {"SOURCE_REVIEW_MANIFEST_V1.json": args.source_review,
             "ADAPTER_CONTROLS.json": args.qualification_dir / "ADAPTER_CONTROLS.json",
             "ADAPTER_QUALIFICATION_OPERATOR.json": args.qualification_dir / "ADAPTER_QUALIFICATION_OPERATOR.json",
             "ROOT_ACTUAL_REVIEW_V1.json": args.root_review}
    for key, path in paths.items():
        require(path.is_absolute() and path.resolve().is_relative_to(BASE), "in-package evidence path")
        data = raw if key == "SOURCE_REVIEW_MANIFEST_V1.json" else read_bytes(path, 8388608, reads, key)
        files[key] = dict(path=str(path), **identity(data))
        docs[key] = strict_json(data)
    frozen = {"schema": ACTUAL_FREEZE_SCHEMA, "status": "qualified_root_reviewed_actual_not_started",
        "files": files, "planned": PLANNED, "source_review_sha256": args.source_review_sha256,
        "entrypoint": "run_handle_actual.py",
        "qualification": {"attempts": 1, "named_cases": 8, "passed": True, "old_suites_rerun": 0}}
    validate_freeze(frozen)
    validate_new_evidence(docs, frozen)
    observed, unused, errors = scan(files, reads, "metadata_freeze_preflight")
    require(not errors and len(observed) == len(files), "source/evidence bytes all match")
    require(args.out.is_absolute() and args.out.resolve().is_relative_to(BASE), "in-package output")
    data = json.dumps(frozen, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    with args.out.open("xb") as stream:
        require(stream.write(data) == len(data), "short actual-freeze write")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"freeze": dict(path=str(args.out), **identity(data)),
        "actual_runs": 0, "qualification_runs": 0, "private_input_reads": 0,
        "metadata_preparation_reads": reads}, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()

