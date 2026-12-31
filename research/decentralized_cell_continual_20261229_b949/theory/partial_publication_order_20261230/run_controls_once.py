"""Run the frozen seven-control object once and preserve its original outputs."""

import argparse
import datetime
import hashlib
import json
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

PINNED_FILES = (
    "joint_edit_interference.py",
    "partial_publication.py",
    "test_partial_publication.py",
    "run_controls_once.py",
    "THEORY_ZH.md",
    "EXECUTION_INTENT.json",
    "INDEPENDENT_STATIC_REVIEW_ZH.md",
)


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def file_identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output-directory", required=True)
    arguments = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", arguments.source_commit):
        raise ValueError("source commit must be the exact externally read-back Git SHA")
    root = Path(__file__).resolve().parent
    manifest_path = root / "SOURCE_MANIFEST.json"
    manifest_before = file_identity(manifest_path)
    manifest = json.loads(manifest_path.read_bytes())
    if manifest["schema"] != "hepta.partial-publication-source.v1":
        raise ValueError("wrong source manifest schema")
    expected = manifest["files"]
    if tuple(item["path"] for item in expected) != PINNED_FILES:
        raise ValueError("source manifest paths differ from the exact seven-file list")
    before = {name: file_identity(root / name) for name in PINNED_FILES}
    for item in expected:
        if before[item["path"]] != {"bytes": item["bytes"], "sha256": item["sha256"]}:
            raise ValueError(f"source identity mismatch: {item['path']}")
    output = Path(arguments.output_directory).resolve()
    output.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, "-B", "-m", "unittest", "-v", "test_partial_publication"]
    started_utc = utc_now()
    started_ns = time.monotonic_ns()
    timeout = 20
    timed_out = False
    try:
        completed = subprocess.run(command, cwd=root, capture_output=True, timeout=timeout, check=False)
        stdout, stderr, returncode = completed.stdout, completed.stderr, completed.returncode
    except subprocess.TimeoutExpired as error:
        timed_out = True
        stdout, stderr, returncode = error.stdout or b"", error.stderr or b"", None
    duration_ns = time.monotonic_ns() - started_ns
    ended_utc = utc_now()
    (output / "stdout.txt").write_bytes(stdout)
    (output / "stderr.txt").write_bytes(stderr)
    after = {name: file_identity(root / name) for name in PINNED_FILES}
    manifest_after = file_identity(manifest_path)
    decoded_stdout = stdout.decode("utf-8", errors="strict")
    decoded_stderr = stderr.decode("utf-8", errors="strict")
    count = re.search(r"(?m)^Ran ([0-9]+) tests? in ", decoded_stderr)
    grid = re.search(r"(?m)^CONFIGURATIONS=([0-9]+); SUBSETS=([0-9]+); MARGINALS=([0-9]+); ORDERS=([0-9]+); NONEMPTY_PREFIXES=([0-9]+); RAW_WEIGHTED_OBJECTIVE_COUNT=([0-9]+)$", decoded_stdout)
    actual_tests = int(count.group(1)) if count else None
    actual_counts = tuple(int(item) for item in grid.groups()) if grid else None
    successful_names = re.findall(r"(?m)^(test_[a-z0-9_]+) \([^\n]+\) \.\.\. ok$", decoded_stderr)
    intent = json.loads((root / "EXECUTION_INTENT.json").read_bytes())
    matched_names = successful_names == intent["top_level_controls"]
    accepted = (
        returncode == 0 and not timed_out and before == after and manifest_before == manifest_after
        and actual_tests == 7 and actual_counts == (27, 432, 864, 648, 2592, 1) and matched_names
        and decoded_stderr.rstrip().endswith("OK")
    )
    record = {
        "schema": "hepta.partial-publication-control-result.v1",
        "request_id": intent["request_id"],
        "source_commit": arguments.source_commit,
        "source_manifest_before": manifest_before,
        "source_manifest_after": manifest_after,
        "argv": command,
        "cwd": str(root),
        "started_at_utc": started_utc,
        "ended_at_utc": ended_utc,
        "duration_ns": duration_ns,
        "subprocess_timeout_seconds": timeout,
        "timed_out": timed_out,
        "exit_code": returncode,
        "python_executable": sys.executable,
        "python_version": sys.version,
        "platform": platform.platform(),
        "source_before": before,
        "source_after": after,
        "source_unchanged": before == after,
        "stdout": file_identity(output / "stdout.txt"),
        "stderr": file_identity(output / "stderr.txt"),
        "actual_top_level_controls": actual_tests,
        "successful_control_names": successful_names,
        "actual_counts": dict(zip(("configurations", "subsets", "marginals", "orders", "nonempty_prefixes", "raw_weighted_objectives"), actual_counts)) if actual_counts else None,
        "control_run_accepted": accepted,
        "model_calls": 0,
        "training_runs": 0,
        "production_owner_writes": 0,
        "hia_executions": 0,
        "scope": "finite exact-rational mathematical controls; no empirical task-quality evidence",
    }
    (output / "RESULT.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0 if accepted else 1


if __name__ == "__main__":
    raise SystemExit(main())
