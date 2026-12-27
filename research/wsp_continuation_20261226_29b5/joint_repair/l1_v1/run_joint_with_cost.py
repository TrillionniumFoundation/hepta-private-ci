"""Measure the entire fresh joint-repair evaluator, including imports and freeze."""
import argparse
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    for name in ("request", "protocol", "outdir", "receipt"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.receipt.exists() or args.outdir.exists():
        raise RuntimeError("fresh output required")
    stdout_path = args.receipt.with_suffix(".stdout.private.log")
    stderr_path = args.receipt.with_suffix(".stderr.private.log")
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start, cpu, forced = time.monotonic(), time.process_time(), False
    command = [sys.executable, str(Path(__file__).with_name("solve_joint_fixed_belief.py")),
               "--request", str(args.request), "--protocol", str(args.protocol), "--outdir", str(args.outdir)]
    with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
        child = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
        try:
            code = child.wait(timeout=45)
        except subprocess.TimeoutExpired:
            forced = True
            os.killpg(child.pid, signal.SIGKILL)
            code = child.wait(timeout=5)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {
        "schema": "hepta.wsp.fixed-b17-joint-repair-process-cost.v1", "exit_code": code,
        "forced_owned_group_kill": forced,
        "child_user_CPU_seconds": after.ru_utime-before.ru_utime,
        "child_system_CPU_seconds": after.ru_stime-before.ru_stime,
        "child_total_CPU_seconds": after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        "child_peak_RSS_KiB": after.ru_maxrss, "wrapper_CPU_seconds": time.process_time()-cpu,
        "wall_seconds": time.monotonic()-start,
        "scope": "complete fresh joint-repair process including interpreter/imports, freeze, 1386 fresh full-B17 constraint outputs, pre-LP exact reference PMFs, one minimum-L1 proposal, eligible candidate full-Actor/dynamic PMF verification and readback; counts record actual branches; excludes previous searches/PMFs and wrapper imports",
        "stdout": {"bytes": stdout_path.stat().st_size, "sha256": hashlib.sha256(stdout_path.read_bytes()).hexdigest()},
        "stderr": {"bytes": stderr_path.stat().st_size, "sha256": hashlib.sha256(stderr_path.read_bytes()).hexdigest()},
    }
    with args.receipt.open("xb") as handle:
        handle.write((json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode())
        handle.flush()
        os.fsync(handle.fileno())
    directory = os.open(args.receipt.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    print(json.dumps(result, sort_keys=True), flush=True)
    if code:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
