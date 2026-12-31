"""Own one frozen local arithmetic run and retain both actual output streams."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

base = Path(__file__).resolve().parent
owner = base / "RUN_OWNER_v1"
owner.mkdir(mode=0o700)
freeze = base / "SOURCE_FREEZE.json"
expected = "afd16f73426c7bad5baf0b90099626148794c4f680457e7e0161f0fa0f76db47"
assert hashlib.sha256(freeze.read_bytes()).hexdigest() == expected
source_before = Path(__file__).read_bytes()
started = time.monotonic()
record = {"complete": False, "returncode": None, "source_sha256": hashlib.sha256(source_before).hexdigest(),
          "freeze_sha256": expected, "timeout_seconds": 60, "native_calls": 0, "model_calls": 0}
try:
    with (owner / "stdout.bin").open("xb") as out, (owner / "stderr.bin").open("xb") as err:
        argv = [sys.executable, "-I", "-S", "-B", str(base / "run_frozen_checks.py"),
                "--freeze", str(freeze), "--output", str(base / "actual_v1")]
        record["argv"] = argv
        result = subprocess.run(argv, stdout=out, stderr=err, stdin=subprocess.DEVNULL, timeout=60, check=False)
        out.flush()
        err.flush()
        os.fsync(out.fileno())
        os.fsync(err.fileno())
        record.update(complete=True, returncode=result.returncode)
except BaseException as error:
    record["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
record["source_unchanged"] = Path(__file__).read_bytes() == source_before
record["elapsed_seconds"] = time.monotonic() - started
record["outputs"] = []
for path in [owner / "stdout.bin", owner / "stderr.bin", base / "actual_v1/RESULT.json"]:
    if path.exists():
        data = path.read_bytes()
        record["outputs"].append({"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
raw = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()
with (owner / "OWNER_RECEIPT.json").open("xb") as stream:
    stream.write(raw)
    stream.flush()
    os.fsync(stream.fileno())
assert (owner / "OWNER_RECEIPT.json").read_bytes() == raw
print(json.dumps(record, sort_keys=True), flush=True)
raise SystemExit(0 if record["complete"] and record["returncode"] == 0 and record["source_unchanged"] else 1)
