"""Materialize one exact reviewed package and exec its original bounded runner."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import sys

EXPECTED_PAYLOAD_SHA256 = "10bda5808d11929181c2ec2823c099b45f6d59c2f28f72c993829794c1436322"
EXPECTED_ENVELOPE_SHA256 = "1fab203ca41d0e0ef9ab3c64d2421c4e893af5d3b617c91dd7f5e4786f4f8dad"
EXPECTED_ROOT = "/var/tmp/hepta-finite-attempt-a77714-r1-20270101"
EXPECTED_FILES = {"__init__.py", "posterior.py", "oracle.py", "run_qualification.py", "PROTOCOL.json"}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def retain(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())

def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)

raw = sys.stdin.buffer.read(1048577)
if len(raw) > 1048576 or sha(raw) != EXPECTED_PAYLOAD_SHA256:
    raise SystemExit("frozen launch payload mismatch")
payload = json.loads(raw)
envelope_bytes = payload["envelope"].encode("utf-8")
if payload["schema"] != "hepta.finite-attempt-launch-payload.v1" or sha(envelope_bytes) != EXPECTED_ENVELOPE_SHA256:
    raise SystemExit("frozen envelope mismatch")
envelope = json.loads(envelope_bytes)
if set(payload["files"]) != EXPECTED_FILES or set(envelope["sources"]) != EXPECTED_FILES:
    raise SystemExit("complete original five-file source package required")
if envelope["output_root"] != EXPECTED_ROOT or sys.flags.optimize != 0:
    raise SystemExit("output root or assertion mode differs")
runtime = envelope["runtime"]
executable = Path(sys.executable).resolve()
if (sys.platform != "linux" or platform.python_version() != runtime["python_version"]
        or str(executable) != runtime["python_executable"]
        or sha(executable.read_bytes()) != runtime["python_sha256"]):
    raise SystemExit("original Python runtime identity differs")
source_bytes = {}
for name, text in payload["files"].items():
    data = text.encode("utf-8")
    expected = envelope["sources"][name]
    if len(data) != expected["bytes"] or sha(data) != expected["sha256"]:
        raise SystemExit("frozen source differs: " + name)
    source_bytes[name] = data
if sha(source_bytes["PROTOCOL.json"]) != envelope["protocol_sha256"]:
    raise SystemExit("original protocol differs")
memory_available = None
for line in Path("/proc/meminfo").read_text().splitlines():
    if line.startswith("MemAvailable:"):
        memory_available = int(line.split()[1]) * 1024
if memory_available is None or memory_available < runtime["minimum_current_memory_available_bytes"]:
    raise SystemExit("bounded memory preflight failed")
disk_free = shutil.disk_usage("/var/tmp").free
if disk_free < runtime["minimum_current_disk_free_bytes"]:
    raise SystemExit("bounded disk preflight failed")
cpu = runtime["selected_cpu"]
if cpu not in os.sched_getaffinity(0):
    raise SystemExit("original selected CPU is no longer available")
os.sched_setaffinity(0, {cpu})
if os.sched_getaffinity(0) != {cpu}:
    raise SystemExit("single CPU affinity was not applied")
os.umask(0o077)
root = Path(EXPECTED_ROOT)
root.mkdir(mode=0o700, exist_ok=False)
source = root / "source"
source.mkdir(mode=0o700)
retain(root / "LAUNCH_PAYLOAD.json", raw)
retain(root / "EXECUTION_ENVELOPE.json", envelope_bytes)
for name, data in source_bytes.items():
    retain(source / name, data)
sync_directory(source)
argv = [str(executable), "-B", "-u", str(source / "run_qualification.py"), "--execute",
        envelope["protocol_sha256"], str(root / "evidence")]
materialization = {
    "status": "ready_before_exec", "envelope_sha256": EXPECTED_ENVELOPE_SHA256,
    "payload_sha256": EXPECTED_PAYLOAD_SHA256, "python_sha256": runtime["python_sha256"],
    "sources": envelope["sources"], "actual_affinity": sorted(os.sched_getaffinity(0)),
    "memory_available_bytes_observed": memory_available, "disk_free_bytes_observed": disk_free,
    "actual_nice": os.getpriority(os.PRIO_PROCESS, 0), "pid": os.getpid(),
    "argv": argv, "numerical_queries_before_exec": 0, "automatic_retry": False,
}
retain(root / "MATERIALIZATION.json", (json.dumps(materialization, sort_keys=True) + "\n").encode())
sync_directory(root)
os.execv(str(executable), argv)
