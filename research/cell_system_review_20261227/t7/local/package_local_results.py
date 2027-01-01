"""Archive an unchanged local T7 attempt without inventing a cloud receipt."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("A regular file is required: " + str(path))
    data = path.read_bytes()
    if len(data) > 33554432:
        raise ValueError("An input exceeds the frozen per-file limit")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--attempt", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = args.repo.resolve() / "research/cell_system_review_20261227/t7"
    attempt = args.attempt.resolve()
    original = {"EXECUTION_PLAN.json", "EXECUTION.json", "child.stdout", "child.stderr"}
    result_names = {"CHILD_ENVIRONMENT.json", "INTERVAL_CHECKS.json", "TRAINING_INPUTS.json",
                    "FIT_RESULTS.json", "FIT_RESULTS.jsonl", "NATIVE_CALLS.jsonl",
                    "NATIVE_RECEIPT.json", "CANDIDATE_CURVES.jsonl", "PREASSESSMENT_BARRIER.json",
                    "ASSESSMENT_INPUTS.json", "RESULT.json"}
    if {path.name for path in attempt.iterdir()} != original | {"results"}:
        raise ValueError("Unexpected local attempt membership")
    if (attempt / "results").is_symlink():
        raise ValueError("A regular results directory is required")
    if {path.name for path in (attempt / "results").iterdir()} != result_names:
        raise ValueError("Unexpected result membership; retain and inspect the original attempt")
    files = {name: read_regular(attempt / name) for name in sorted(original)}
    files.update({"results/" + name: read_regular(attempt / "results" / name)
                  for name in sorted(result_names)})
    for name in ("SOURCE_LOCK.json", "PROTOCOL.json"):
        files["t7/" + name] = read_regular(root / name)
    lock = json.loads(files["t7/SOURCE_LOCK.json"])
    for name, expected in lock["files"].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.parent.resolve()) or digest(read_regular(path)) != expected:
            raise ValueError("Frozen source mismatch: " + name)
    plan = json.loads(files["EXECUTION_PLAN.json"])
    execution = json.loads(files["EXECUTION.json"])
    if any(execution.get(key) != value for key, value in plan.items()):
        raise ValueError("Original execution report does not preserve its plan")
    if (plan["execution_environment"] != "local Linux bounded research child"
            or plan["source_lock_sha256"] != digest(files["t7/SOURCE_LOCK.json"])
            or execution["successful_child"] is not True or execution["exit_code"] != 0
            or execution["timeout"] is not False or execution["result_exists"] is not True
            or execution["changed_sources_after_execution"] != []):
        raise ValueError("The original local execution did not complete unchanged")
    manifest = {name: {"bytes": len(data), "sha256": digest(data)} for name, data in files.items()}
    files["OUTPUT_MANIFEST.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    if len(files) != 18 or sum(map(len, files.values())) > 134217728:
        raise ValueError("Unexpected archive size or member count")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as destination:
        with gzip.GzipFile(filename="", mode="wb", fileobj=destination, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w", format=tarfile.USTAR_FORMAT) as archive:
                for name, data in sorted(files.items()):
                    info = tarfile.TarInfo(name)
                    info.size, info.mode, info.mtime = len(data), 0o644, 0
                    archive.addfile(info, io.BytesIO(data))
    raw = args.output.read_bytes()
    receipt = {"schema": "hepta.t7.local-archive.v1", "filename": args.output.name,
               "bytes": len(raw), "sha256": digest(raw), "members": len(files),
               "execution_mode": "local-bounded", "source_freeze_commit": plan["freeze_commit_supplied_by_root"],
               "source_lock_sha256": plan["source_lock_sha256"],
               "source_copies_added_for_packaging": ["t7/SOURCE_LOCK.json", "t7/PROTOCOL.json"],
               "original_attempt_modified": False, "cloud_execution_claimed": False}
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
