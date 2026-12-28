#!/usr/bin/env python3
"""One bounded saved-data arithmetic run; unknown/failed work is never replayed."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

root = Path(__file__).resolve().parent
envelope = json.loads((root / "EXECUTION_ENVELOPE_FROZEN.json").read_text())
for name, pin in envelope["files"].items():
    raw = Path(pin["path"]).read_bytes()
    assert len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], name
assert not (root / "RESULT.json").exists()
with (root / "LAUNCH_INTENT.json").open("x") as f:
    json.dump({"schema": "hepta.alpha-envelope.once-intent.v1", "envelope": envelope,
               "pid": os.getpid(), "new_model": 0}, f, indent=2)
    f.flush()
    os.fsync(f.fileno())
began = time.monotonic()
before = resource.getrusage(resource.RUSAGE_CHILDREN)
process = subprocess.Popen([envelope["files"]["python_executable"]["path"], "-I", "-S", "-B", str(root / "alpha_envelope.py"),
                            str(root / "PROTOCOL_FROZEN.json")],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                           cwd=root)
timed_out = False
try:
    stdout, stderr = process.communicate(timeout=15)
except subprocess.TimeoutExpired:
    timed_out = True
    os.killpg(process.pid, signal.SIGKILL)
    stdout, stderr = process.communicate(timeout=2)
after = resource.getrusage(resource.RUSAGE_CHILDREN)
for name, raw in [("stdout.txt", stdout), ("stderr.txt", stderr)]:
    with (root / name).open("xb") as f:
        f.write(raw)
result = root / "RESULT.json"
receipt = {"schema": "hepta.alpha-envelope.supervisor.v1", "returncode": process.returncode,
           "wall_timeout": timed_out, "wall_seconds": time.monotonic()-began,
           "child_cpu_seconds": after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
           "worker_runs": 1, "automatic_retry": False,
           "result_exists": result.exists(),
           "result_sha256": hashlib.sha256(result.read_bytes()).hexdigest() if result.exists() else None}
with (root / "SUPERVISOR_RESULT.json").open("x") as f:
    json.dump(receipt, f, indent=2)
    f.write("\n")
print(json.dumps(receipt))
sys.exit(0 if process.returncode == 0 and not timed_out else 1)
