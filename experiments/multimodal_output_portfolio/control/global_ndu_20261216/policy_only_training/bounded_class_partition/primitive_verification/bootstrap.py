"""Create-only source staging, then exec the one frozen engineering supervisor."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

START = time.monotonic()
EXPECTED = "57ac9af4e40ddb838c0b16294a101fe67800e88d4cdccd1f4eca0f1eee724966"
EXPECTED_BYTES = 74251
TASK = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-bounded-partition-primitives-20261217-v1")
NAMES = {"strict_intervals.py", "partition_rows.py", "STRICT_INTERVALS_PROOF_ZH.md",
         "verify_strict_intervals.py", "bounded_runner.py", "PROTOCOL_ZH.md"}


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def write(path, raw):
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(path.read_bytes() == raw, "staged bytes differ")


need(sys.platform == "darwin" and sys.version_info[:3] == (3, 9, 6)
     and sys.flags.isolated == 1 and sys.flags.optimize == 0
     and sys.dont_write_bytecode is True, "frozen Mac interpreter")
raw = sys.stdin.buffer.read(1024**2 + 1)
need(len(raw) == EXPECTED_BYTES <= 1024**2 and hashlib.sha256(raw).hexdigest() == EXPECTED,
     "exact frozen stdin bundle")
bundle = json.loads(raw)
need(bundle["schema"] == "hepta.strict-intervals.mac-source-bundle.v1"
     and bundle["task_directory"] == str(TASK)
     and bundle["idempotency_key"] == "ndu-bounded-partition-primitives-20261217-v1"
     and set(bundle["source_files"]) == NAMES, "frozen source contract")
sources = {}
for name, entry in bundle["source_files"].items():
    content = entry["content"].encode("utf-8")
    need(identity(content) == entry["identity"], "source pin: " + name)
    sources[name] = content
need(sum(len(value) for value in sources.values()) == bundle["source_aggregate_bytes"], "source bytes")
need(len(raw) + sum(len(value) for value in sources.values()) + 65536 <= 1024**2,
     "retained staging/input/receipt budget")
argv = ["/usr/bin/python3", "-I", "-B", str(TASK / "staged" / "bounded_runner.py"),
        "--source-dir", str(TASK / "staged"), "--output", str(TASK / "run_01"),
        "--runner-sha256", bundle["source_files"]["bounded_runner.py"]["identity"]["sha256"]]
need(bundle["argv"] == argv and TASK.parent == TASK.parent.resolve(strict=True)
     and stat.S_ISDIR(TASK.parent.stat().st_mode), "fixed parent/argv")
TASK.mkdir(mode=0o700)
staged = TASK / "staged"
staged.mkdir(mode=0o700)
write(TASK / "input_bundle.json", raw)
for name, content in sources.items():
    write(staged / name, content)
receipt = {"schema": "hepta.strict-intervals.create-only-source-stage.v1",
           "stage_bytes_verified": True, "gate_execution_result": "not_yet_observed",
           "bundle": identity(raw), "sources": {name: identity(value) for name, value in sources.items()},
           "elapsed_seconds_before_receipt": time.monotonic() - START,
           "python": sys.version, "nice": os.getpriority(os.PRIO_PROCESS, 0),
           "scientific_executions": 0, "automatic_retry": False}
receipt_raw = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
need(len(receipt_raw) <= 65536, "stage receipt cap")
write(TASK / "source_stage_receipt.json", receipt_raw)
for directory in (staged, TASK):
    fd = os.open(str(directory), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
os.execv("/usr/bin/python3", argv)
