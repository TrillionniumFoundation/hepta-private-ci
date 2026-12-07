#!/usr/bin/env python3
"""Run exact checks and retain original stdout/stderr plus an execution ledger."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path,
                        help="New result directory; existing directories are refused")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    target = args.out.resolve()
    target.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    source_names = ["check_age_reset.py", "check_residual_contract.py", "verify_trace.py",
                    "TRACE_RESET_FIXTURE.json", "replay.py", "TABLES.json"]
    source_hashes = {name: sha(root / name) for name in source_names}
    ledger = {"schema": "hepta.hcsn.error-contract-replay-ledger.v1",
              "started_utc": started, "python": sys.version, "platform": platform.platform(),
              "source_sha256": source_hashes,
              "observation_scope": "actual local execution of exact rational/emulated scalar checks",
              "retained_inputs_reconstructed_this_run": False,
              "historical_note": "An earlier age/reset stdout-only run passed; an attempted log write then failed ENOSPC. This directory contains a fresh, recorded replay of retained byte-identical inputs, not the lost log.",
              "runs": []}
    commands = [("check_age_reset.py", "TABLES.json"),
                ("check_residual_contract.py", "TABLES.json"),
                ("verify_trace.py", "TRACE_RESET_FIXTURE.json")]
    for name, input_name in commands:
        argv = [sys.executable, str(root / name), str(root / input_name)]
        tick = time.monotonic_ns()
        result = subprocess.run(argv, cwd=root, capture_output=True, check=False)
        elapsed = time.monotonic_ns() - tick
        stem = Path(name).stem
        stdout_path, stderr_path = target / (stem + ".stdout.json"), target / (stem + ".stderr.txt")
        stdout_path.write_bytes(result.stdout)
        stderr_path.write_bytes(result.stderr)
        record = {"argv": argv, "exit_code": result.returncode, "elapsed_ns": elapsed,
                  "stdout_file": stdout_path.name, "stdout_bytes": len(result.stdout),
                  "stdout_sha256": sha(stdout_path), "stderr_file": stderr_path.name,
                  "stderr_bytes": len(result.stderr), "stderr_sha256": sha(stderr_path)}
        ledger["runs"].append(record)
        if result.returncode:
            ledger["success"] = False
            break
        value = json.loads(result.stdout)
        if value.get("verified") is not True:
            ledger["success"] = False
            record["error"] = "Checker did not explicitly verify its result"
            break
    else:
        ledger["success"] = True
    ledger["finished_utc"] = datetime.now(timezone.utc).isoformat()
    if source_hashes != {name: sha(root / name) for name in source_names}:
        ledger["success"] = False
        ledger["error"] = "A source changed while the replay was running"
    (target / "RUN.json").write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n")
    print(json.dumps(ledger, indent=2, sort_keys=True))
    raise SystemExit(0 if ledger["success"] else 1)


if __name__ == "__main__":
    main()
