"""Source-bound transitional observer: one process and one budget per ELF link.

Only byte transport, RW-to-RX image mapping and the fixed borrowed-buffer call
live here. HIA admits ELF, computes its full layout and emits every output byte.
There is no parser, emitter, compiler import, subprocess or fallback linker.
"""
import ctypes
from hashlib import sha256
import json
import mmap
import os
from pathlib import Path
import resource
import struct
import sys
import time

CAPACITY = 1 << 20
MAX_OBJECT = CAPACITY + 1024
MAX_ARTIFACT = 2 * CAPACITY
MAGIC = int.from_bytes(b"HIAELF01", "little")
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
LIMITS = {
    resource.RLIMIT_CPU: (10, 10), resource.RLIMIT_AS: (256 << 20, 256 << 20),
    resource.RLIMIT_STACK: (8 << 20, 8 << 20),
    resource.RLIMIT_FSIZE: (16 << 20, 16 << 20),
    resource.RLIMIT_NOFILE: (32, 32), resource.RLIMIT_CORE: (0, 0),
}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate request key")
        result[key] = value
    return result


def bounded(path, maximum):
    with Path(path).open("rb") as stream:
        data = stream.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("input file exceeds its closed extent")
    return data


def main():
    started = time.monotonic_ns()
    if len(sys.argv) != 2:
        raise ValueError("exactly one request path required")
    for number, limits in LIMITS.items():
        resource.setrlimit(number, limits)
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
    libc.prctl.restype = ctypes.c_int
    if libc.prctl(4, 0, 0, 0, 0) or libc.prctl(3, 0, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "disable native child dumps")
    observed = {str(number): list(resource.getrlimit(number)) for number in LIMITS}
    assert all(tuple(observed[str(number)]) == limits for number, limits in LIMITS.items())
    proc_limits = Path("/proc/self/limits").read_text()
    proc_start = int(Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19])
    request_raw = bounded(sys.argv[1], 65536)
    request = json.loads(request_raw, object_pairs_hook=unique)
    if set(request) != {"schema", "image", "image_sha256", "source", "source_sha256", "output"}:
        raise ValueError("closed stream request fields differ")
    if request["schema"] != "codex.hia.shared-stream-request.v1":
        raise ValueError("stream request schema differs")
    image = bounded(request["image"], 4 * CAPACITY)
    source = bounded(request["source"], MAX_OBJECT)
    if not image or len(source) < 64:
        raise ValueError("empty image or truncated object")
    if sha256(image).hexdigest() != request["image_sha256"] or sha256(source).hexdigest() != request["source_sha256"]:
        raise ValueError("source or image digest differs")
    if Path(request["output"]).resolve() in {Path(request["source"]).resolve(), Path(request["image"]).resolve()}:
        raise ValueError("output aliases an input")
    mapped = mmap.mmap(-1, len(image), prot=mmap.PROT_READ | mmap.PROT_WRITE)
    mapped.write(image)
    address = ctypes.addressof(ctypes.c_char.from_buffer(mapped))
    libc.mprotect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
    libc.mprotect.restype = ctypes.c_int
    if libc.mprotect(address, len(image), mmap.PROT_READ | mmap.PROT_EXEC):
        raise OSError(ctypes.get_errno(), "mprotect native image")
    signature = [ctypes.c_void_p, ctypes.c_uint64] * 3
    entry = ctypes.CFUNCTYPE(ctypes.c_uint64, *signature)(address)
    prefix, tail = source[:CAPACITY], source[CAPACITY:]
    source_before = b"\x91" * 32 + prefix + b"\x92" * 32
    source_array = ctypes.create_string_buffer(source_before, len(source_before))
    offset, total, chunks = 0, 0, []
    digest = sha256()
    forbidden = [name for name in sys.modules if name.startswith("hepta.") or name.startswith("generate_hia_")]
    if forbidden:
        raise ValueError("forbidden compiler module imported")
    with Path(request["output"]).open("xb") as stream:
        while True:
            workspace = bytearray(256) + tail
            struct.pack_into("<QQQQ", workspace, 0, MAGIC, len(source), offset, total)
            workspace_before = b"\xE7" * 32 + bytes(workspace) + b"\xE8" * 32
            scratch = ctypes.create_string_buffer(workspace_before, len(workspace_before))
            output_before = b"\xD3" * 32 + b"\xA5" * CAPACITY + b"\xD4" * 32
            output = ctypes.create_string_buffer(output_before, len(output_before))
            call_start = time.monotonic_ns()
            returned = entry(ctypes.byref(source_array, 32), len(prefix),
                             ctypes.byref(output, 32), CAPACITY,
                             ctypes.byref(scratch, 32), len(workspace))
            call_elapsed = time.monotonic_ns() - call_start
            if returned in {INVALID, SHORT} or not 0 < returned <= CAPACITY:
                raise ValueError("native stream refused or returned invalid status")
            actual_workspace = scratch.raw[32:-32]
            actual_total, actual_written = struct.unpack_from("<QQ", actual_workspace, 32)
            if not 0 < actual_total <= MAX_ARTIFACT or actual_written != returned:
                raise ValueError("native stream extent differs")
            if total and actual_total != total:
                raise ValueError("native stream total changed between windows")
            total = actual_total
            if offset > total or returned != min(CAPACITY, total - offset):
                raise ValueError("native stream offset/count differs")
            if source_array.raw != source_before:
                raise ValueError("native stream changed input or guards")
            if scratch.raw[:32] != b"\xE7" * 32 or scratch.raw[-32:] != b"\xE8" * 32:
                raise ValueError("native stream changed workspace guards")
            if (actual_workspace[:32] != workspace[:32]
                    or actual_workspace[48:64] != workspace[48:64]
                    or actual_workspace[256:] != tail):
                raise ValueError("native stream changed request or object tail")
            if output.raw[:32] != b"\xD3" * 32 or output.raw[-32:] != b"\xD4" * 32:
                raise ValueError("native stream changed output guards")
            if output.raw[32 + returned:-32] != b"\xA5" * (CAPACITY - returned):
                raise ValueError("native stream changed output tail")
            data = output.raw[32:32 + returned]
            stream.write(data)
            digest.update(data)
            chunks.append({"offset": offset, "written": returned, "total": total,
                           "sha256": sha256(data).hexdigest(), "native_elapsed_ns": call_elapsed,
                           "pid": os.getpid(), "process_start_ticks": proc_start,
                           "input_unchanged": True, "request_tail_guards_unchanged": True})
            offset += returned
            if offset == total:
                break
            if len(chunks) >= 2:
                raise ValueError("derived artifact bound requires at most two windows")
    if offset != total:
        raise ValueError("incomplete output")
    if bounded(request["image"], 4 * CAPACITY) != image or bounded(request["source"], MAX_OBJECT) != source:
        raise ValueError("input changed during complete operation")
    if any(resource.getrlimit(number) != limits for number, limits in LIMITS.items()):
        raise ValueError("resource limit changed during windows")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    print(json.dumps({
        "schema": "codex.hia.shared-stream-invocation.v1", "status": "returned",
        "request_sha256": sha256(request_raw).hexdigest(),
        "image_sha256": sha256(image).hexdigest(), "source_sha256": sha256(source).hexdigest(),
        "source_bytes": len(source), "output_sha256": digest.hexdigest(), "output_bytes": total,
        "chunks": chunks, "input_unchanged": True, "pid": os.getpid(),
        "process_start_ticks": proc_start, "limits": observed, "proc_limits": proc_limits,
        "dumpable": 0, "per_buffer_capacity": CAPACITY, "maximum_workspace_bytes": 256 + len(tail),
        "one_process_for_complete_operation": True, "per_segment_limit_reset": False,
        "elapsed_ns": time.monotonic_ns() - started,
        "cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
        "forbidden_compiler_modules_loaded": forbidden,
        "runtime_python": True, "runtime_linker": False,
    }, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
