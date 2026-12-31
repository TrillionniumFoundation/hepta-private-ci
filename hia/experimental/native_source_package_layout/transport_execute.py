"""One cumulative transport deadline and exact custody of all returned windows."""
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

if sys.flags.optimize:
    raise RuntimeError("source transport refuses Python optimization")

CAPACITY = 1 << 20
WINDOW = CAPACITY - 64 - (32 + 192 * 128)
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
        require(key not in result, "duplicate transport field")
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


def span(plan, offset, count):
    """Select a bounded contiguous slice of the captured opaque source stream."""
    require(type(offset) is int and type(count) is int and 0 <= offset < 64 << 20
            and 1 <= count <= WINDOW, "transport window bound differs")
    members = struct.unpack_from("<Q", plan, 8)[0]
    first, length, cursor = 0, 0, 0
    for index in range(members):
        _, start, size, _ = struct.unpack_from("<4Q", plan, 32 + 192 * index)
        left, right = max(start, offset), min(start + size, offset + count)
        if left < right:
            at = cursor + left - start
            if length:
                require(at == first + length, "opaque span is not contiguous")
            else:
                first = at
            length += right - left
        cursor += size
    require(length <= count, "opaque payload exceeds its wire window")
    return first, length


def plan_extent(plan, source_length):
    """Admit only transport extents; the HIA kernel validates every layout byte."""
    require(type(plan) is bytes and 224 <= len(plan) <= 32 + 192 * 128,
            "transport plan extent differs")
    require(plan[:8] == b"HIAREL01", "transport plan header differs")
    members, reserved, total = struct.unpack_from("<3Q", plan, 8)
    require(1 <= members <= 128 and len(plan) == 32 + 192 * members and reserved == 0
            and 24 <= total <= 64 << 20 and 1 <= source_length <= 64 << 20,
            "transport plan count or total differs")
    covered, opaque = 24, 0
    for index in range(members):
        at, start, size, label = struct.unpack_from("<4Q", plan, 32 + 192 * index)
        require(at == covered and 7 <= label <= 123 and start == at + 24 + label
                and 1 <= size <= CAPACITY and start + size <= total,
                "transport plan member extent differs")
        covered = start + size
        opaque += size
    require(covered == total and opaque == source_length, "transport plan complete extent differs")
    return total


def layout(source, plan):
    require(type(source) is bytes and type(plan) is bytes, "immutable opaque source and layout bytes required")
    return plan_extent(plan, len(source))


def frame(source, plan, offset, count):
    first, length = span(plan, offset, count)
    require(first + length <= len(source), "opaque source span exceeds captured bytes")
    return (struct.pack("<8Q", 2, len(plan), len(source), offset, count, first, length, 0)
            + plan + source[first:first + length])


def validate_invocation(invocation, expected, data, source, plan):
    total = layout(source, plan)
    for key, value in expected.items():
        require(type(invocation.get(key)) is type(value) and invocation[key] == value,
                "transport invocation differs: " + key)
    require(type(invocation.get("pid")) is int and invocation["pid"] > 0
            and type(invocation.get("process_start_ticks")) is int
            and invocation["process_start_ticks"] > 0, "transport process identity missing")
    require(type(invocation.get("output_bytes")) is int and invocation["output_bytes"] == total
            and len(data) == total and invocation.get("output_sha256") == sha(data),
            "complete transport output differs")
    chunks = invocation.get("chunks")
    require(isinstance(chunks, list) and len(chunks) == (total + WINDOW - 1) // WINDOW,
            "transport window inventory differs")
    offset = 0
    for chunk in chunks:
        count = min(WINDOW, total - offset)
        raw = frame(source, plan, offset, count)
        required = {"offset": offset, "written": count, "total": total,
            "pid": invocation["pid"], "process_start_ticks": invocation["process_start_ticks"],
            "input_unchanged": True, "request_tail_guards_unchanged": True,
            "output_guards_unchanged": True, "workspace_guards_unchanged": True,
            "input_bytes": len(raw), "input_sha256": sha(raw), "output_capacity": CAPACITY,
            "output_buffer_sha256": sha(data[offset:offset + count] + b"\xA5" * (CAPACITY - count)),
            "abi_status": 0, "workspace_bytes": 0, "sha256": sha(data[offset:offset + count])}
        require(isinstance(chunk, dict) and all(type(chunk.get(k)) is type(v) and chunk[k] == v
                for k, v in required.items()), "transport window sequence/identity/guards differ")
        require(type(chunk.get("native_elapsed_ns")) is int and chunk["native_elapsed_ns"] >= 0,
                "transport call timing missing")
        offset += count
    require(offset == total and invocation.get("final_offset") == total, "incomplete transport coverage")
    return chunks


def invoke(image, expected_image_sha256, source, plan, directory, *, deadline=None):
    started = time.monotonic()
    if deadline is None:
        deadline = started + 20
    require(type(deadline) in (int, float) and math.isfinite(deadline)
            and 0 < deadline - started <= 20, "invalid or expired cumulative transport deadline")

    def check_deadline():
        if time.monotonic() >= deadline:
            raise TimeoutError("complete transport invocation exceeded its 20 second deadline")

    total = layout(source, plan)
    image, directory = Path(image), Path(directory)
    image_bytes = bounded(image, 4 * CAPACITY)
    observer = bounded(HERE / "transport_child.py", CAPACITY)
    require(image_bytes and sha(image_bytes) == expected_image_sha256, "selected transport image differs")
    check_deadline()
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "observer.py").write_bytes(observer)
    (directory / "opaque-source.bin").write_bytes(source)
    (directory / "plan.bin").write_bytes(plan)
    record = {
        "schema": "codex.hia.source-package-transport-driver.v1", "status": "running",
        "observer_sha256": sha(observer), "image_sha256": expected_image_sha256,
        "source_sha256": sha(source), "source_bytes": len(source),
        "plan_sha256": sha(plan), "plan_bytes": len(plan),
        "budget_wall_seconds": 20, "budget_cpu_seconds": 10,
        "segments_share_one_process": True, "per_segment_limit_reset": False,
        "runtime_python": True, "runtime_linker": False, "producer_executed": False,
        "budget_scope": "one child CPU limit; one cumulative transport deadline including host custody",
        "stdout_file": "output.partial.bin", "source_file": "opaque-source.bin", "plan_file": "plan.bin",
    }
    fd, process, selector = -1, None, None
    try:
        check_deadline()
        fd = os.memfd_create("hia-transport-immutable-source", os.MFD_ALLOW_SEALING)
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
        source_capture = str((directory / "opaque-source.bin").resolve(strict=True))
        request = {
            "schema": "codex.hia.source-package-transport-request.v1",
            "image": str(image.resolve(strict=True)), "image_sha256": expected_image_sha256,
            "source_fd": fd, "source_identity": identity, "source_capture": source_capture,
            "source_sha256": sha(source), "source_bytes": len(source),
            "plan": str((directory / "plan.bin").resolve(strict=True)), "plan_sha256": sha(plan),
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
                require(len(data) + len(chunk) <= total, "transport emitted bytes beyond complete extent")
                data.extend(chunk)
            check_deadline()
            code = process.wait(timeout=max(0, deadline - time.monotonic()))
        record["returncode"] = code
        require(code == 0 and not bounded(directory / "stderr", CAPACITY), "transport child failed or wrote stderr")
        data = bytes(data)
        require(len(data) == total, "transport transport truncated")
        invocation_raw = bounded(directory / "invocation.json", CAPACITY)
        invocation = json.loads(invocation_raw, object_pairs_hook=unique)
        expected = {
            "schema": "codex.hia.source-package-transport-invocation.v1", "status": "returned",
            "request_sha256": sha(raw), "image_sha256": expected_image_sha256,
            "source_sha256": sha(source), "source_bytes": len(source), "source_identity": identity,
            "source_capture": source_capture, "plan_sha256": sha(plan), "plan_bytes": len(plan),
            "input_unchanged": True, "ordered_coverage": True, "dumpable": 0,
            "per_buffer_capacity": CAPACITY, "maximum_window_bytes": WINDOW, "workspace_bytes": 0,
            "one_process_for_complete_operation": True, "per_segment_limit_reset": False,
            "runtime_python": True, "runtime_linker": False, "producer_executed": False,
            "forbidden_compiler_modules_loaded": [],
            "limits": {str(number): list(value) for number, value in LIMITS.items()},
        }
        chunks = validate_invocation(invocation, expected, data, source, plan)
        require(invocation["pid"] == process.pid, "transport PID differs from launched process")
        require(bounded(image, 4 * CAPACITY) == image_bytes
                and bounded(HERE / "transport_child.py", CAPACITY) == observer
                and bounded(directory / "observer.py", CAPACITY) == observer
                and bounded(directory / "opaque-source.bin", len(source)) == source
                and bounded(directory / "plan.bin", 32 + 192 * 128) == plan
                and bounded(directory / "request.json", 65536) == raw
                and bounded(directory / "output.partial.bin", total) == data,
                "transport captured inputs/output changed")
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
            record.update(status="failed", error="TimeoutError: complete transport deadline exceeded")
        (directory / "driver.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
        if successful and (record["status"] != "returned" or expired or time.monotonic() >= deadline):
            record.update(status="failed", error="TimeoutError or capture error: complete transport gate failed",
                          elapsed_seconds=time.monotonic() - started)
            (directory / "driver.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
            raise TimeoutError("complete transport gate failed")
