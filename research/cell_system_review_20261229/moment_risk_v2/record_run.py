"""Retain one local command, its exact streams, status, and source identities."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", required=True)
    parser.add_argument("--source", action="append", default=[])
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not args.label.replace("_", "").replace("-", "").isalnum():
        raise ValueError("simple unique run label required")
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        raise ValueError("command required")
    root = Path(__file__).resolve().parents[3]
    output = Path(__file__).resolve().parent / args.label
    output.mkdir(exist_ok=False)
    sources = {}
    for relative in args.source:
        data = (root / relative).read_bytes()
        sources[relative] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    clock = time.perf_counter()
    result = subprocess.run(command, cwd=root, env=env, capture_output=True)
    elapsed = time.perf_counter() - clock
    (output / "stdout.log").write_bytes(result.stdout)
    (output / "stderr.log").write_bytes(result.stderr)
    receipt = {
        "schema": "hepta.moment-risk-v2.local-execution.v1",
        "execution_kind": "local CPU numerical regression; no training or Colab",
        "cwd": str(root), "argv": command, "started_utc": started,
        "elapsed_seconds": elapsed, "exit_code": result.returncode,
        "environment_overrides": {k: env[k] for k in
                                  ("PYTHONDONTWRITEBYTECODE", "OPENBLAS_NUM_THREADS",
                                   "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
        "source_sha256_before_execution": sources,
        "streams": {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                    for name, data in (("stdout.log", result.stdout),
                                       ("stderr.log", result.stderr))},
    }
    (output / "EXECUTION.json").write_text(json.dumps(receipt, indent=2) + "\n")
    sys.stdout.buffer.write(result.stdout)
    sys.stderr.buffer.write(result.stderr)
    print(json.dumps({"evidence": str(output), "exit_code": result.returncode,
                      "elapsed_seconds": elapsed}))
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())

