#!/usr/bin/env python3
"""Bound the single new four-arm F32 storage qualification and all its child processes."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    root = Path(args.root).resolve()
    raw = (root / "PROTOCOL_FROZEN.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.protocol_sha256:
        raise ValueError("protocol digest mismatch")
    protocol = json.loads(raw)
    if str(root) != protocol["fixed_root"]:
        raise ValueError("fixed root mismatch")
    with (root / "SUPERVISOR_CLAIM.json").open("x") as stream:
        json.dump({"protocol_sha256": args.protocol_sha256,
            "utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}, stream)
        stream.flush()
        os.fsync(stream.fileno())
    env = os.environ.copy()
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
        env[key] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    start = time.monotonic()
    timeout = False
    with (root / "SCIENCE.stdout").open("xb") as sout, (root / "SCIENCE.stderr").open("xb") as serr:
        process = subprocess.Popen([sys.executable, str(root / "source/precision_once.py"),
            "--root", str(root), "--protocol-sha256", args.protocol_sha256],
            stdout=sout, stderr=serr, env=env, start_new_session=True)
        try:
            rc = process.wait(timeout=protocol["outer_wall_seconds"])
        except subprocess.TimeoutExpired:
            timeout = True
            os.killpg(process.pid, signal.SIGKILL)
            rc = process.wait()
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"returncode": rc, "timed_out": timeout,
        "wall_seconds": time.monotonic() - start,
        "child_user_seconds": usage.ru_utime, "child_system_seconds": usage.ru_stime,
        "maxrss_linux_kib": usage.ru_maxrss,
        "protocol_sha256": args.protocol_sha256, "attempts": 1,
        "utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    with (root / "SUPERVISOR_RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
    print(json.dumps(result, sort_keys=True), flush=True)

if __name__ == "__main__":
    main()
