"""Retain process wall time and failures, including imports and receipt writes."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

here = Path(__file__).resolve().parent
protocol_sha = hashlib.sha256((here / "PROTOCOL.json").read_bytes()).hexdigest()
if protocol_sha != "d04cbd265299f4d7f95aa79c090541814f7f54e3322e8c1be940ea05db0ac312":
    raise ValueError("the registered protocol changed")
log_path = here / "process.log.txt"
if log_path.exists():
    raise FileExistsError("keep the previous process receipt before rerunning")
started = time.perf_counter_ns()
with log_path.open("w") as log:
    process = subprocess.Popen([sys.executable, str(here / "run_comparison.py")],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in process.stdout:
        print(line, end="", flush=True)
        log.write(line)
        log.flush()
    code = process.wait()
elapsed = time.perf_counter_ns() - started
receipt = dict(command=["python", "run_comparison.py"], returncode=code,
               process_wall_ns=elapsed, protocol_sha256=protocol_sha,
               log_sha256=hashlib.sha256(log_path.read_bytes()).hexdigest(),
               source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in here.glob("*.py")})
(here / "process_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
raise SystemExit(code)
