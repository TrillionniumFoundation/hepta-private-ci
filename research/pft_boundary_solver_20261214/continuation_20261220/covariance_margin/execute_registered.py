"""Bound one registered model run; preserve process logs and its exit receipt."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    freeze_path = source / "SOURCE_FREEZE.json"
    freeze_sha_before = hashlib.sha256(freeze_path.read_bytes()).hexdigest()
    if args.output.exists():
        raise ValueError("a registered output already exists; inspect it instead of replaying")
    argv = [sys.executable, "-u", "-B", str(source / "run_covariance_experiment.py"),
            "--model", str(args.model.resolve()), "--output", str(args.output.resolve())]
    start_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    start = time.monotonic()
    timed_out = False
    with args.output.with_suffix(".stdout.log").open("x") as out, args.output.with_suffix(".stderr.log").open("x") as err:
        environment = os.environ.copy()
        environment["MALLOC_ARENA_MAX"] = "2"
        process = subprocess.Popen(argv, stdout=out, stderr=err, start_new_session=True, env=environment)
        try:
            process.wait(timeout=1200)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGINT)
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    args.output.mkdir(exist_ok=True)
    freeze_read_error = None
    try:
        freeze_sha_after = hashlib.sha256(freeze_path.read_bytes()).hexdigest()
    except Exception as error:
        freeze_sha_after, freeze_read_error = None, repr(error)
    freeze_unchanged = freeze_sha_before == freeze_sha_after
    wrapper_exit_code = process.returncode
    if wrapper_exit_code == 0 and (timed_out or not freeze_unchanged):
        wrapper_exit_code = 1
    receipt = {"schema": "pft.covariance-execution.v1", "source_commit": args.source_commit,
               "argv": argv, "started_utc": start_utc,
               "finished_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
               "wall_seconds": time.monotonic() - start, "returncode": process.returncode,
               "timed_out": timed_out, "timeout_seconds": 1200, "environment_overrides": {"MALLOC_ARENA_MAX": "2"},
               "source_freeze_sha256": freeze_sha_before,
               "source_freeze_sha256_after": freeze_sha_after,
               "source_freeze_unchanged": freeze_unchanged,
               "source_freeze_final_read_error": freeze_read_error,
               "wrapper_exit_code": wrapper_exit_code,
               "logs": {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                        for p in (args.output.with_suffix(".stdout.log"), args.output.with_suffix(".stderr.log"))}}
    with (args.output / "EXECUTION_RECEIPT.json").open("x") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(json.dumps(receipt), flush=True)
    raise SystemExit(wrapper_exit_code)


if __name__ == "__main__":
    main()
