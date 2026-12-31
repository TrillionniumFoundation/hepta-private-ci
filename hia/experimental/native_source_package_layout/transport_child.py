"""One source-bound process and one resource budget for all transport windows."""
import ctypes
import fcntl
from hashlib import sha256
import json
import mmap
import os
from pathlib import Path
import resource
import stat
import struct
import sys
import time

if sys.flags.optimize:
    raise RuntimeError("source transport refuses Python optimization")

CAPACITY = 1 << 20
WINDOW = CAPACITY - 64 - (32 + 192 * 128)
U64 = (1 << 64) - 1
LIMITS = {
    resource.RLIMIT_CPU: (10, 10), resource.RLIMIT_AS: (256 << 20, 256 << 20),
    resource.RLIMIT_STACK: (8 << 20, 8 << 20), resource.RLIMIT_FSIZE: (16 << 20, 16 << 20),
    resource.RLIMIT_NOFILE: (32, 32), resource.RLIMIT_CORE: (0, 0),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate request key")
        result[key] = value
    return result


def bounded(path, maximum):
    with Path(path).open("rb") as stream:
        raw = stream.read(maximum + 1)
    require(len(raw) <= maximum, "input exceeds closed extent")
    return raw


def source_identity(fd, length):
    info = os.fstat(fd)
    require(stat.S_ISREG(info.st_mode) and info.st_size == length, "source extent differs")
    seals = fcntl.fcntl(fd, getattr(fcntl, "F_GET_SEALS", 1034))
    require(seals == 15, "source must retain all immutable memfd seals")
    digest, offset = sha256(), 0
    while offset < length:
        raw = os.pread(fd, min(CAPACITY, length - offset), offset)
        require(raw, "sealed source truncated")
        digest.update(raw)
        offset += len(raw)
    return {"device": info.st_dev, "inode": info.st_ino, "bytes": length,
            "seals": seals, "sha256": digest.hexdigest()}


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


def frame(fd, length, plan, offset, count):
    first, size = span(plan, offset, count)
    require(first + size <= length, "opaque source span exceeds sealed bytes")
    body = os.pread(fd, size, first)
    require(len(body) == size, "sealed opaque payload truncated")
    raw = struct.pack("<8Q", 2, len(plan), length, offset, count, first, size, 0) + plan + body
    require(288 <= len(raw) <= CAPACITY, "transport frame exceeds original buffer bound")
    return raw


def write_all(fd, data):
    view = memoryview(data)
    while view:
        count = os.write(fd, view)
        require(count > 0, "output transport stopped")
        view = view[count:]


def main():
    started = time.monotonic_ns()
    require(len(sys.argv) == 2, "one closed request path required")
    for number, limits in LIMITS.items():
        resource.setrlimit(number, limits)
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
    libc.prctl.restype = ctypes.c_int
    if libc.prctl(4, 0, 0, 0, 0) or libc.prctl(3, 0, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "disable transport child dumps")
    observed = {str(number): list(resource.getrlimit(number)) for number in LIMITS}
    require(all(tuple(observed[str(number)]) == limits for number, limits in LIMITS.items()),
            "transport limits differ")
    proc_limits = Path("/proc/self/limits").read_text()
    proc_start = int(Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19])
    request_raw = bounded(sys.argv[1], 65536)
    request = json.loads(request_raw, object_pairs_hook=unique)
    require(set(request) == {"schema", "image", "image_sha256", "source_fd", "source_identity",
            "source_capture", "source_sha256", "source_bytes", "plan", "plan_sha256", "invocation"},
            "closed transport request fields differ")
    require(request["schema"] == "codex.hia.source-package-transport-request.v1", "request schema differs")
    fd, length = request["source_fd"], request["source_bytes"]
    require(type(fd) is int and fd >= 3 and type(length) is int and 1 <= length <= 64 << 20,
            "source extent or descriptor differs")
    plan = bounded(request["plan"], 32 + 192 * 128)
    total = plan_extent(plan, length)
    identity = source_identity(fd, length)
    require(identity == request["source_identity"] and identity["sha256"] == request["source_sha256"],
            "sealed source identity differs")
    require(sha256(plan).hexdigest() == request["plan_sha256"], "plan identity differs")
    image = bounded(request["image"], 4 * CAPACITY)
    require(image and sha256(image).hexdigest() == request["image_sha256"], "transport image differs")
    mapped = mmap.mmap(-1, len(image), prot=mmap.PROT_READ | mmap.PROT_WRITE)
    mapped.write(image)
    address = ctypes.addressof(ctypes.c_char.from_buffer(mapped))
    libc.mprotect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
    libc.mprotect.restype = ctypes.c_int
    if libc.mprotect(address, len(image), mmap.PROT_READ | mmap.PROT_EXEC):
        raise OSError(ctypes.get_errno(), "mprotect admitted transport image")
    entry = ctypes.CFUNCTYPE(ctypes.c_uint64, *([ctypes.c_void_p, ctypes.c_uint64] * 3))(address)
    forbidden = [name for name in sys.modules if name.startswith("hepta.") or name.startswith("generate_hia_")]
    require(not forbidden, "forbidden compiler module imported")
    offset, chunks, digest = 0, [], sha256()
    while offset < total:
        count = min(WINDOW, total - offset)
        raw = frame(fd, length, plan, offset, count)
        source_before = b"\x91" * 32 + raw + b"\x92" * 32
        source = ctypes.create_string_buffer(source_before, len(source_before))
        output_before = b"\xD3" * 32 + b"\xA5" * CAPACITY + b"\xD4" * 32
        output = ctypes.create_string_buffer(output_before, len(output_before))
        workspace_before = b"\xE7" * 32 + b"\xE8" * 32
        workspace = ctypes.create_string_buffer(workspace_before, len(workspace_before))
        call_start = time.monotonic_ns()
        returned = entry(ctypes.byref(source, 32), len(raw), ctypes.byref(output, 32),
                         CAPACITY, ctypes.byref(workspace, 32), 0)
        elapsed = time.monotonic_ns() - call_start
        require(returned == count, "transport refused or returned different ABI/count")
        require(source.raw == source_before and workspace.raw == workspace_before,
                "transport changed input or workspace guards")
        require(output.raw[:32] == b"\xD3" * 32 and output.raw[-32:] == b"\xD4" * 32
                and output.raw[32 + count:-32] == b"\xA5" * (CAPACITY - count),
                "transport changed output guards or tail")
        data = output.raw[32:32 + count]
        write_all(1, data)
        digest.update(data)
        chunks.append({"offset": offset, "written": count, "total": total,
            "sha256": sha256(data).hexdigest(), "native_elapsed_ns": elapsed,
            "pid": os.getpid(), "process_start_ticks": proc_start,
            "input_unchanged": True, "request_tail_guards_unchanged": True,
            "output_guards_unchanged": True, "workspace_guards_unchanged": True,
            "input_bytes": len(raw), "input_sha256": sha256(raw).hexdigest(),
            "output_capacity": CAPACITY,
            "output_buffer_sha256": sha256(output.raw[32:-32]).hexdigest(),
            "abi_status": 0, "workspace_bytes": 0})
        offset += count
    require(offset == total, "incomplete transport output")
    require(source_identity(fd, length) == identity and bounded(request["plan"], 32 + 192 * 128) == plan
            and bounded(request["image"], 4 * CAPACITY) == image,
            "transport inputs changed during operation")
    require(all(resource.getrlimit(number) == limits for number, limits in LIMITS.items()),
            "transport resource limits changed")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    invocation = {
        "schema": "codex.hia.source-package-transport-invocation.v1", "status": "returned",
        "request_sha256": sha256(request_raw).hexdigest(),
        "image_sha256": sha256(image).hexdigest(),
        "source_sha256": request["source_sha256"], "source_bytes": length,
        "source_identity": identity, "source_capture": request["source_capture"],
        "plan_sha256": sha256(plan).hexdigest(), "plan_bytes": len(plan),
        "output_sha256": digest.hexdigest(), "output_bytes": total,
        "chunks": chunks, "input_unchanged": True, "ordered_coverage": True,
        "final_offset": offset, "pid": os.getpid(), "process_start_ticks": proc_start,
        "limits": observed, "proc_limits": proc_limits, "dumpable": 0,
        "per_buffer_capacity": CAPACITY, "maximum_window_bytes": WINDOW, "workspace_bytes": 0,
        "one_process_for_complete_operation": True, "per_segment_limit_reset": False,
        "elapsed_ns": time.monotonic_ns() - started,
        "cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
        "forbidden_compiler_modules_loaded": forbidden,
        "runtime_python": True, "runtime_linker": False, "producer_executed": False,
    }
    with Path(request["invocation"]).open("x") as stream:
        stream.write(json.dumps(invocation, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
