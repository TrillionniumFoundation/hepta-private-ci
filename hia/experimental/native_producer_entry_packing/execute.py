"""One cumulative packing deadline and exact custody of all returned windows."""
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import selectors
import stat
import struct
import subprocess
import sys
import time

CAPACITY = 1 << 20
WINDOW = CAPACITY - 240 - 1024
U64 = (1 << 64) - 1
HERE = Path(__file__).resolve().parent
LIMITS = {
    resource.RLIMIT_CPU: (10, 10), resource.RLIMIT_AS: (256 << 20, 256 << 20),
    resource.RLIMIT_STACK: (8 << 20, 8 << 20), resource.RLIMIT_FSIZE: (16 << 20, 16 << 20),
    resource.RLIMIT_NOFILE: (32, 32), resource.RLIMIT_CORE: (0, 0),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate packing field")
        result[key] = value
    return result


def bounded(path, maximum):
    path = Path(path)
    info = path.stat()
    require(stat.S_ISREG(info.st_mode) and info.st_size <= maximum, "bounded regular input required")
    with path.open("rb") as stream:
        raw = stream.read(maximum + 1)
    require(len(raw) <= maximum, "input grew beyond closed extent")
    return raw


def layout(source, stub):
    require(type(source) is bytes and type(stub) is bytes, "immutable source/stub bytes required")
    length, size = len(source), len(stub)
    require(176 <= length <= U64 - 15 and 8 <= size <= 1024 and stub[-8:] == b"\0" * 8,
            "packing source/stub extent differs")
    aligned = (length + 15) & ~15
    require(aligned <= U64 - 0x400000 and aligned + size <= U64, "packing layout overflows u64")
    return aligned + size


def frame(source, stub, offset, count):
    first = min(len(source), max(offset, 176))
    last = max(first, min(len(source), offset + count))
    return (struct.pack("<8Q", 1, len(source), len(stub), offset, count, 0, 0, 0)
            + source[:176] + stub + source[first:last])


def validate_invocation(invocation, expected, data, source, stub):
    total = layout(source, stub)
    for key, value in expected.items():
        require(type(invocation.get(key)) is type(value) and invocation[key] == value,
                "packing invocation differs: " + key)
    require(type(invocation.get("pid")) is int and invocation["pid"] > 0
            and type(invocation.get("process_start_ticks")) is int
            and invocation["process_start_ticks"] > 0, "packing process identity missing")
    require(type(invocation.get("output_bytes")) is int and invocation["output_bytes"] == total
            and len(data) == total and invocation.get("output_sha256") == sha(data),
            "complete packing output differs")
    chunks = invocation.get("chunks")
    require(isinstance(chunks, list) and len(chunks) == (total + WINDOW - 1) // WINDOW,
            "packing window inventory differs")
    offset = 0
    for chunk in chunks:
        count = min(WINDOW, total - offset)
        raw = frame(source, stub, offset, count)
        required = {"offset": offset, "written": count, "total": total,
            "pid": invocation["pid"], "process_start_ticks": invocation["process_start_ticks"],
            "input_unchanged": True, "request_tail_guards_unchanged": True,
            "output_guards_unchanged": True, "workspace_guards_unchanged": True,
            "input_bytes": len(raw), "input_sha256": sha(raw), "output_capacity": CAPACITY,
            "output_buffer_sha256": sha(data[offset:offset + count] + b"\xA5" * (CAPACITY - count)),
            "abi_status": 0, "workspace_bytes": 0, "sha256": sha(data[offset:offset + count])}
        require(isinstance(chunk, dict) and all(type(chunk.get(k)) is type(v) and chunk[k] == v
                for k, v in required.items()), "packing window sequence/identity/guards differ")
        require(type(chunk.get("native_elapsed_ns")) is int and chunk["native_elapsed_ns"] >= 0,
                "packing call timing missing")
        offset += count
    require(offset == total and invocation.get("final_offset") == total, "incomplete packing coverage")
    return chunks


def invoke(image, expected_image_sha256, source, stub, directory, *, deadline=None):
    started = time.monotonic()
    if deadline is None:
        deadline = started + 20
    require(type(deadline) in (int, float) and math.isfinite(deadline)
            and 0 < deadline - started <= 20, "invalid or expired cumulative packing deadline")

    def check_deadline():
        if time.monotonic() >= deadline:
            raise TimeoutError("complete packing invocation exceeded its 20 second deadline")

    total = layout(source, stub)
    image, directory = Path(image), Path(directory)
    image_bytes = bounded(image, 4 * CAPACITY)
    observer = bounded(HERE / "child.py", CAPACITY)
    require(image_bytes and sha(image_bytes) == expected_image_sha256, "selected packing image differs")
    check_deadline()
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "observer.py").write_bytes(observer)
    (directory / "source.elf").write_bytes(source)
    (directory / "stub.bin").write_bytes(stub)
    record = {
        "schema": "codex.hia.producer-entry-packing-driver.v1", "status": "running",
        "observer_sha256": sha(observer), "image_sha256": expected_image_sha256,
        "source_sha256": sha(source), "source_bytes": len(source),
        "stub_sha256": sha(stub), "stub_bytes": len(stub),
        "budget_wall_seconds": 20, "budget_cpu_seconds": 10,
        "segments_share_one_process": True, "per_segment_limit_reset": False,
        "runtime_python": True, "runtime_linker": False, "producer_executed": False,
        "budget_scope": "one child CPU limit; one cumulative packing deadline including host custody",
        "stdout_file": "output.partial.bin", "source_file": "source.elf", "stub_file": "stub.bin",
    }
    fd, process, selector = -1, None, None
    try:
        check_deadline()
        fd = os.memfd_create("hia-packing-immutable-source", os.MFD_ALLOW_SEALING)
        view = memoryview(source)
        while view:
            check_deadline()
            count = os.write(fd, view[:CAPACITY])
            require(count > 0, "immutable source transport stopped")
            view = view[count:]
        fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
        seals, info = fcntl.fcntl(fd, getattr(fcntl, "F_GET_SEALS", 1034)), os.fstat(fd)
        require(seals == 15 and info.st_size == len(source), "source memfd not sealed exactly")
        identity = {"device": info.st_dev, "inode": info.st_ino, "bytes": len(source),
                    "seals": seals, "sha256": sha(source)}
        source_capture = str((directory / "source.elf").resolve(strict=True))
        request = {
            "schema": "codex.hia.producer-entry-packing-request.v1",
            "image": str(image.resolve(strict=True)), "image_sha256": expected_image_sha256,
            "source_fd": fd, "source_identity": identity, "source_capture": source_capture,
            "source_sha256": sha(source), "source_bytes": len(source),
            "stub": str((directory / "stub.bin").resolve(strict=True)), "stub_sha256": sha(stub),
            "invocation": str((directory / "invocation.json").resolve()),
        }
        raw = (json.dumps(request, indent=2, sort_keys=True) + "\n").encode()
        (directory / "request.json").write_bytes(raw)
        command = [sys.executable, "-I", "-S", "-B", str(directory / "observer.py"),
                   str(directory / "request.json")]
        environment = dict(os.environ)
        removed = sorted(k for k in environment if k.startswith("HEPTA_") and k != "HEPTA_RUNTIME_JOB_ID")
        for key in removed:
            del environment[key]
        record.update(command=command, request_sha256=sha(raw), source_identity=identity,
                      removed_selector_keys=removed, runtime_job_id=environment.get("HEPTA_RUNTIME_JOB_ID"))
        check_deadline()
        data = bytearray()
        with (directory / "stderr").open("xb") as stderr, (directory / "output.partial.bin").open("xb") as stdout:
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=stderr,
                                       pass_fds=(fd,), env=environment)
            os.set_blocking(process.stdout.fileno(), False)
            selector = selectors.DefaultSelector()
            selector.register(process.stdout, selectors.EVENT_READ)
            while True:
                check_deadline()
                if not selector.select(max(0, deadline - time.monotonic())):
                    check_deadline()
                    continue
                chunk = os.read(process.stdout.fileno(), 65536)
                if not chunk:
                    break
                stdout.write(chunk)
                require(len(data) + len(chunk) <= total, "packing emitted bytes beyond complete extent")
                data.extend(chunk)
            check_deadline()
            code = process.wait(timeout=max(0, deadline - time.monotonic()))
        record["returncode"] = code
        require(code == 0 and not bounded(directory / "stderr", CAPACITY), "packing child failed or wrote stderr")
        data = bytes(data)
        require(len(data) == total, "packing transport truncated")
        invocation_raw = bounded(directory / "invocation.json", CAPACITY)
        invocation = json.loads(invocation_raw, object_pairs_hook=unique)
        expected = {
            "schema": "codex.hia.producer-entry-packing-invocation.v1", "status": "returned",
            "request_sha256": sha(raw), "image_sha256": expected_image_sha256,
            "source_sha256": sha(source), "source_bytes": len(source), "source_identity": identity,
            "source_capture": source_capture, "stub_sha256": sha(stub), "stub_bytes": len(stub),
            "input_unchanged": True, "ordered_coverage": True, "dumpable": 0,
            "per_buffer_capacity": CAPACITY, "maximum_window_bytes": WINDOW, "workspace_bytes": 0,
            "one_process_for_complete_operation": True, "per_segment_limit_reset": False,
            "runtime_python": True, "runtime_linker": False, "producer_executed": False,
            "forbidden_compiler_modules_loaded": [],
            "limits": {str(number): list(value) for number, value in LIMITS.items()},
        }
        chunks = validate_invocation(invocation, expected, data, source, stub)
        require(invocation["pid"] == process.pid, "packing PID differs from launched process")
        require(bounded(image, 4 * CAPACITY) == image_bytes
                and bounded(HERE / "child.py", CAPACITY) == observer
                and bounded(directory / "observer.py", CAPACITY) == observer
                and bounded(directory / "source.elf", len(source)) == source
                and bounded(directory / "stub.bin", 1024) == stub
                and bounded(directory / "request.json", 65536) == raw
                and bounded(directory / "output.partial.bin", total) == data,
                "packing captured inputs/output changed")
        require(fcntl.fcntl(fd, getattr(fcntl, "F_GET_SEALS", 1034)) == 15
                and os.fstat(fd).st_size == len(source), "immutable source seals changed")
        check_deadline()
        record.update(status="returned", output_bytes=total, output_sha256=sha(data),
                      chunks=len(chunks), invocation_sha256=sha(invocation_raw),
                      pid=invocation["pid"], process_start_ticks=invocation["process_start_ticks"],
                      ordered_coverage=True, final_offset=total, input_unchanged=True)
        return record, data
    except BaseException as error:
        record.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        if process is not None:
            if process.poll() is None:
                process.kill()
                process.wait()
            if process.stdout is not None:
                process.stdout.close()
        if selector is not None:
            selector.close()
        if fd >= 0:
            os.close(fd)
        successful = record["status"] == "returned"
        record["elapsed_seconds"] = time.monotonic() - started
        for name, maximum in (("stderr", CAPACITY), ("output.partial.bin", total + 65536)):
            path = directory / name
            if path.exists():
                try:
                    captured = bounded(path, maximum)
                    label = "stdout" if name == "output.partial.bin" else name
                    record[label + "_sha256"] = sha(captured)
                    record[label + "_bytes"] = len(captured)
                except BaseException as error:
                    record.update(status="failed", error="capture: " + type(error).__name__ + ": " + str(error))
        expired = time.monotonic() >= deadline
        if successful and expired:
            record.update(status="failed", error="TimeoutError: complete packing deadline exceeded")
        (directory / "driver.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
        if successful and (record["status"] != "returned" or expired or time.monotonic() >= deadline):
            record.update(status="failed", error="TimeoutError or capture error: complete packing gate failed",
                          elapsed_seconds=time.monotonic() - started)
            (directory / "driver.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
            raise TimeoutError("complete packing gate failed")
