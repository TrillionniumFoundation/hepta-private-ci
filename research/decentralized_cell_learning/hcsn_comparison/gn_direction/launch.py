"""Record the complete preregistered follow-up process and preserve failures."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

here = Path(__file__).resolve().parent
protocol_sha = hashlib.sha256((here / "PROTOCOL.json").read_bytes()).hexdigest()
if protocol_sha != "8c8d7302afca7c885465cbe15d256558426a558e33e329c6095690a13a3c5540":
    raise ValueError("the separately registered protocol changed")
log_path = here / "process.log.txt"
if log_path.exists():
    raise FileExistsError("preserve the previous process receipt")
started = time.perf_counter_ns()
with log_path.open("w") as log:
    process = subprocess.Popen([sys.executable, str(here / "compare.py")],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in process.stdout:
        print(line, end="", flush=True)
        log.write(line)
        log.flush()
    code = process.wait()
elapsed = time.perf_counter_ns()-started
receipt = dict(command=["python", "compare.py"], returncode=code,
               process_wall_ns=elapsed, protocol_sha256=protocol_sha,
               log_sha256=hashlib.sha256(log_path.read_bytes()).hexdigest(),
               source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in here.glob("*.py")},
               meter_source_sha256=hashlib.sha256((here.parent / "meter.py").read_bytes()).hexdigest())
(here / "process_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
raise SystemExit(code)
