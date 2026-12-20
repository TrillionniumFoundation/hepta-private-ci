"""Copy pinned prepared data-only receiver bytes into one new namespace.

No receiver/model/codec/solver import or process invocation occurs here.
The complete wire is uploaded separately; process stdin carries no large payload.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-phase1-negative-receiver-v1")
WIRE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-phase1-negative-receiver-v1.STAGE_INPUT.json")
WIRE_SIZE = 834069
WIRE_SHA = "90b3f8a6fe6356cdab3377b94df1a7b9d0885080eac9053a61da7abb279d55fd"
EXPECTED = {
    "INPUT.json", "source/receive_negative.py", "source/subspace_receiver_core.py", "source/receive_rational.py",
    "inputs/media_result.original.json", "inputs/media_execution.original.json", "inputs/old_media_acceptance.original.json",
    "inputs/phase1_science_status6.original.json", "inputs/phase1_science_read1.original.json",
    "inputs/phase1_science_read2.original.json", "inputs/phase1_science_read3.original.json",
    "inputs/phase1_science_read4.original.json", "inputs/ROOT_SCIENCE_REQUEST.original.json",
    "inputs/ROOT_SCIENCE_START.original.json",
}
START, CPU = time.monotonic(), time.process_time()
CHECKS, WRITTEN = 0, []


def need(ok, why):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(why)
    if time.monotonic() - START > 20 or time.process_time() - CPU > 5:
        raise RuntimeError("fixed pure-byte staging work budget")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def alarm(number, _frame):
    raise RuntimeError("fixed pure-byte staging resource signal " + str(number))


def regular(path, size, digest):
    before = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISREG(before.st_mode)
         and not path.is_symlink() and before.st_nlink == 1 and before.st_size == size
         and 0 <= size <= 2 << 20, "canonical bounded regular staging input")
    with path.open("rb") as handle:
        opened = os.fstat(handle.fileno())
        raw = handle.read(size + 1)
        closed = os.fstat(handle.fileno())
    after = path.lstat()
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stamp(before) == stamp(opened) == stamp(closed) == stamp(after)
         and len(raw) == size and sha(raw) == digest, "stable full staging bytes")
    return raw


def publish(path, raw):
    need(path.parent in (TASK, TASK / "source", TASK / "inputs")
         and not path.exists() and not path.is_symlink(), "new prepared-file destination only")
    with path.open("xb") as handle:
        need(handle.write(raw) == len(raw), "complete prepared byte write")
        handle.flush()
        os.fsync(handle.fileno())
    need(regular(path, len(raw), sha(raw)) == raw, "complete prepared postimage")


def main():
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGXCPU, alarm)
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    signal.alarm(30)
    os.umask(0o077)
    wire = regular(WIRE, WIRE_SIZE, WIRE_SHA)
    obj = json.loads(wire)
    need(obj["schema"] == "phase-I-negative-data-stage-input.v1" and obj["task"] == str(TASK),
         "fixed independent data-only namespace")
    rows = obj["files"]
    need(len(rows) == len(EXPECTED) == 14 and {r["relative"] for r in rows} == EXPECTED,
         "complete prepared file menu")
    prepared = []
    for row in rows:
        raw = base64.b64decode(row["base64"], validate=True)
        need(len(raw) == row["bytes"] and sha(raw) == row["sha256"] and len(raw) <= 1 << 20,
             "complete decoded prepared payload identity")
        prepared.append((row, raw))
    need(sum(len(raw) for _row, raw in prepared) == 623381, "complete payload byte total")
    need(TASK.is_absolute() and TASK.resolve() == TASK and not TASK.exists() and not TASK.is_symlink(),
         "never overwrite an earlier receiver task")
    TASK.mkdir(mode=0o700, exist_ok=False)
    for name in ("source", "inputs", "tmp"):
        (TASK / name).mkdir(mode=0o700, exist_ok=False)
    for row, raw in prepared:
        path = TASK / row["relative"]
        publish(path, raw)
        WRITTEN.append({"path": str(path), "bytes": len(raw), "sha256": sha(raw)})
    need(regular(WIRE, WIRE_SIZE, WIRE_SHA) == wire, "wire postimage unchanged")
    report = {"schema": "phase-I-negative-data-staging.v1", "normal": True,
              "task": str(TASK), "wire": {"path": str(WIRE), "bytes": WIRE_SIZE, "sha256": WIRE_SHA},
              "files": WRITTEN, "file_count": 14, "payload_bytes": 623381,
              "data_receiver_executions": 0, "scientific_calls": 0, "codec_calls": 0,
              "checks_before_marker": CHECKS, "python": sys.version,
              "cpu_seconds": time.process_time() - CPU, "wall_seconds": time.monotonic() - START}
    publish(TASK / "STAGING.json", canonical(report))
    descriptor = os.open(TASK, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    print(canonical(report).decode("ascii"), end="", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(canonical({"normal": False, "task": str(TASK), "exception_type": type(error).__name__,
                         "exception": str(error), "written_prefix": WRITTEN,
                         "data_receiver_executions": 0, "scientific_calls": 0}).decode("ascii"), end="", flush=True)
        raise
