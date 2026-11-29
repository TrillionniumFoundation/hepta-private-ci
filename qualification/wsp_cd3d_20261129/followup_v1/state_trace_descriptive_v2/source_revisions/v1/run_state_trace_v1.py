#!/usr/bin/env python3
"""Single isolated historical-state audit. No retry; no producer import."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

# Pins follow exact original d5 producer and frozen descriptive-source review.
SOURCE_NAME = "describe_historical_states_v1.py"
SOURCE_SHA256 = "5df908cdd8abf26c2e9b58494211f4dad2b4f647d9221496164a56051974c2b3"
PROTOCOL_NAME = "STATE_TRACE_PROTOCOL_V1.json"
PROTOCOL_SHA256 = "418c4dc91dd16552b66e9fd5ea075be67d8e9ce54d0adc35da402f8e48c29886"
PYTHON_SHA256 = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
PYTHON_BYTES = 7477160
PRODUCER_SHA256 = "d5a046e04c1cbbcde539250c49c1a5ab83e7d4a325cd18e0c2448c98330d7c0e"
ARCHIVE_PATH = "/home/qian-qi/.local/state/hepta-wsp-avtext-cd3d-20261128/workspace/research_repro/hepta_full_encoder_forward_v1/results/BASELINE_TRACE.npz"
MAX_SUPERVISOR_SECONDS = 10.0
MAX_CHILD_SECONDS = 8.0
ADDRESS_SPACE = 128 * 1024 * 1024


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_file(path, maximum):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "input kind")
        require(0 <= before.st_size <= maximum, "input size")
        pieces, remaining = [], before.st_size
        while remaining:
            raw = os.read(fd, min(remaining, 1 << 20))
            require(bool(raw), "early input EOF")
            pieces.append(raw)
            remaining -= len(raw)
        require(os.read(fd, 1) == b"", "input grew")
        after = os.fstat(fd)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                "input changed")
        return b"".join(pieces)
    finally:
        os.close(fd)


def write_once(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            require(n > 0, "short receipt write")
            view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    parent = os.open(str(path.parent), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)
    return {"path": path.name, "bytes": len(raw), "sha256": digest(raw)}


def limit_child():
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    resource.setrlimit(resource.RLIMIT_FSIZE, (524288, 524288))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))


def main():
    started = time.monotonic()
    deadline = started + MAX_SUPERVISOR_SECONDS
    root = Path(__file__).resolve(strict=True).parent
    require(len(SOURCE_SHA256) == 64 and len(PROTOCOL_SHA256) == 64, "unsealed draft runner")
    require(sys.flags.isolated == 1 and sys.dont_write_bytecode is True, "isolated no-bytecode launch required")
    python = Path(sys.executable).resolve(strict=True)
    require(str(python) == "/usr/bin/python3.14" and sys.version_info[:3] == (3, 14, 4), "interpreter identity")
    python_bytes = read_file(python, PYTHON_BYTES)
    require(len(python_bytes) == PYTHON_BYTES and digest(python_bytes) == PYTHON_SHA256, "interpreter SHA")
    del python_bytes
    source_path = root / SOURCE_NAME
    source_raw = read_file(source_path, 65536)
    protocol_raw = read_file(root / PROTOCOL_NAME, 32768)
    require(digest(source_raw) == SOURCE_SHA256 and digest(protocol_raw) == PROTOCOL_SHA256, "source/protocol SHA")
    protocol = json.loads(protocol_raw)
    require(protocol["status"] == "SEALED_FOR_SINGLE_HISTORICAL_TRACE_DESCRIPTION", "protocol not sealed")
    require(protocol["producer"]["sha256"] == PRODUCER_SHA256, "producer identity")
    producer_path = root / protocol["producer"]["path"]
    producer_raw = read_file(producer_path, 32768)
    require(len(producer_raw) == 24788 and digest(producer_raw) == PRODUCER_SHA256, "producer bytes")
    require(protocol["artifact"]["path"] == ARCHIVE_PATH, "archive path")
    claim = {
        "schema": "hepta.historical-state-trace.claim.v1",
        "attempt_key": "historical-state-trace-v1-cd3d-20261129",
        "source_sha256": SOURCE_SHA256, "protocol_sha256": PROTOCOL_SHA256,
        "runner_sha256": digest(read_file(__file__, 65536)),
        "interpreter": {"path": str(python), "bytes": PYTHON_BYTES, "sha256": PYTHON_SHA256, "version": list(sys.version_info[:3])},
        "artifact": protocol["artifact"], "selected_members": protocol["selected_members"],
        "maximum_decoded_arrays": 6, "new_model_forwards": 0, "label_reads": 0,
        "retries": 0, "supervisor_pid": os.getpid(),
    }
    claim_identity = write_once(root / "RUN_ONCE_CLAIM_V1.json", claim)
    stdout_path, stderr_path = root / "STATE_TRACE_STDOUT_V1.log", root / "STATE_TRACE_STDERR_V1.log"
    result_path = root / "STATE_TRACE_DESCRIPTION_V1.json"
    require(not result_path.exists(), "preexisting result")
    stdout_fd = os.open(stdout_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    stderr_fd = os.open(stderr_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    process = None
    timed_out = False
    launch_error = None
    kill_sent = False
    reaped = False
    child_started = None
    return_code = None
    try:
        remaining = deadline - time.monotonic() - 1.0
        require(remaining > 0, "supervisor budget exhausted before child")
        child_timeout = min(MAX_CHILD_SECONDS, remaining)
        command = [str(python), "-I", "-B", str(source_path), "--archive", ARCHIVE_PATH,
                   "--output", str(result_path), "--approved-column-binding", PRODUCER_SHA256,
                   "--producer-source", str(producer_path)]
        child_started = time.monotonic()
        process = subprocess.Popen(command, cwd=root, stdin=subprocess.DEVNULL,
                                   stdout=stdout_fd, stderr=stderr_fd,
                                   start_new_session=True, preexec_fn=limit_child,
                                   env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "TZ": "UTC"})
        try:
            return_code = process.wait(timeout=child_timeout)
            reaped = True
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, signal.SIGKILL)
                kill_sent = True
            except ProcessLookupError:
                pass
            try:
                return_code = process.wait(timeout=max(0.01, deadline - time.monotonic()))
                reaped = True
            except subprocess.TimeoutExpired:
                reaped = False
    except BaseException as error:
        launch_error = {"type": type(error).__name__, "message": str(error)}
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
                kill_sent = True
                return_code = process.wait(timeout=max(0.01, deadline - time.monotonic()))
                reaped = True
            except BaseException as cleanup_error:
                launch_error["cleanup_error"] = {"type": type(cleanup_error).__name__, "message": str(cleanup_error)}
    finally:
        os.fsync(stdout_fd)
        os.fsync(stderr_fd)
        os.close(stdout_fd)
        os.close(stderr_fd)
    stdout_raw, stderr_raw = read_file(stdout_path, 524288), read_file(stderr_path, 524288)
    result_identity = None
    description = None
    if result_path.exists():
        result_raw = read_file(result_path, 262144)
        result_identity = {"path": result_path.name, "bytes": len(result_raw), "sha256": digest(result_raw)}
        description = json.loads(result_raw)
    elapsed = time.monotonic() - started
    completed = bool(return_code == 0 and reaped and not timed_out and not launch_error
                     and elapsed <= MAX_SUPERVISOR_SECONDS and description is not None
                     and description.get("status") == "COMPLETE_DESCRIPTIVE_READ_ONLY"
                     and description.get("source_sha256") == SOURCE_SHA256
                     and description.get("producer_sha256") == PRODUCER_SHA256
                     and description.get("counts") == {
                         "selected_arrays_decoded": 6, "selected_f32_values": 829440,
                         "selected_payload_bytes": 3317760, "hidden_arrays_decoded": 0,
                         "other_arrays_decoded": 0, "model_forwards": 0, "gradient_steps": 0,
                         "checkpoint_decodes": 0, "label_reads": 0, "weight_mutations": 0})
    process_receipt = {
        "schema": "hepta.historical-state-trace.process.v1",
        "status": "COMPLETE_WITHIN_DECLARED_BUDGET" if completed else "FAIL_OR_INCOMPLETE",
        "scope": "Descriptive historical state read only; not model or economic quality PASS",
        "claim": claim_identity, "source_sha256": SOURCE_SHA256, "protocol_sha256": PROTOCOL_SHA256,
        "supervisor_pid": os.getpid(), "child_pid": process.pid if process else None,
        "child_exit_code": return_code, "child_reaped": reaped, "timed_out": timed_out,
        "sigkill_sent_to_owned_child_group": kill_sent, "launch_error": launch_error,
        "elapsed_supervisor_to_receipt_preparation_seconds": elapsed,
        "elapsed_child_to_receipt_preparation_seconds": time.monotonic() - child_started if child_started else None,
        "limits": {"supervisor_seconds": MAX_SUPERVISOR_SECONDS, "child_wall_seconds": MAX_CHILD_SECONDS,
                   "child_cpu_seconds": 8, "child_address_space_bytes": ADDRESS_SPACE},
        "child_resource_usage": {"user_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime,
                                 "system_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
                                 "max_rss_kib_linux": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss},
        "stdout": {"path": stdout_path.name, "bytes": len(stdout_raw), "sha256": digest(stdout_raw)},
        "stderr": {"path": stderr_path.name, "bytes": len(stderr_raw), "sha256": digest(stderr_raw)},
        "result": result_identity, "automatic_retry": False,
        "model_forwards": 0, "training_steps": 0, "label_reads": 0, "checkpoint_mutations": 0,
    }
    receipt_identity = write_once(root / "STATE_TRACE_PROCESS_V1.json", process_receipt)
    print(json.dumps({"process": receipt_identity, "result": result_identity,
                      "status": process_receipt["status"]}, sort_keys=True))
    return 0 if completed else 1


if __name__ == "__main__":
    raise SystemExit(main())
