"""Record a bounded local reader/test command, without overwriting evidence."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", required=True)
    parser.add_argument("--source", action="append", required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9_]+", args.label):
        parser.error("label must be a simple evidence-directory name")
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("command is required")
    root = Path(__file__).resolve().parents[3]
    output = Path(__file__).resolve().parent / args.label
    paths = [root / name for name in args.source]
    before = {name: hashlib.sha256(path.read_bytes()).hexdigest()
              for name, path in zip(args.source, paths)}
    output.mkdir(exist_ok=False)
    started = time.perf_counter()
    process = subprocess.run(command, cwd=root, capture_output=True, check=False)
    elapsed = time.perf_counter() - started
    (output / "stdout.txt").write_bytes(process.stdout)
    (output / "stderr.txt").write_bytes(process.stderr)
    after = {name: hashlib.sha256(path.read_bytes()).hexdigest()
             for name, path in zip(args.source, paths)}
    receipt = {
        "schema": "hepta.assessment-summary-v2.local-command-receipt.v1",
        "command": command, "cwd": str(root), "exit_code": process.returncode,
        "completed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "elapsed_seconds": elapsed, "python": sys.version, "numpy": np.__version__,
        "sources_before": before, "sources_after": after, "sources_unchanged": before == after,
        "stdout_sha256": hashlib.sha256(process.stdout).hexdigest(),
        "stderr_sha256": hashlib.sha256(process.stderr).hexdigest(),
        "recorder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope": "Local saved-evidence reader/unit tests only; no model, training, SLSQP or DP.",
    }
    (output / "COMMAND_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"label": args.label, "exit_code": process.returncode,
                      "sources_unchanged": before == after, "evidence": str(output)}))
    return process.returncode


if __name__ == "__main__":
    raise SystemExit(main())
