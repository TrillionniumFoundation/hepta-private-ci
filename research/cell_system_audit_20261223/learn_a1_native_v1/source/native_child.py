"""One isolated f0 invocation; full raw buffers and pre-call intent are durable."""
import sys
sys.dont_write_bytecode = True
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import time
from custody import admit_go, admit_source, require, sha, write_json

def guarded(initial):
    body = initial if initial else b"\xa5"
    raw = b"\xd3" * 32 + body + b"\x3d" * 32
    allocation = ctypes.create_string_buffer(raw, len(raw))
    return allocation, ctypes.c_void_p(ctypes.addressof(allocation) + 32), raw

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", required=True, type=Path)
    parser.add_argument("--library-sha256", required=True)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-length", required=True, type=int)
    parser.add_argument("--workspace-length", required=True, type=int)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--execution-go", required=True, type=Path)
    arguments = parser.parse_args()
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "native target")
    admit_go(arguments.execution_go, arguments.source_manifest, "qualify")
    source = Path(__file__).resolve().parent
    frozen = admit_source(source, arguments.source_manifest)
    evidence = arguments.evidence.resolve()
    require(evidence.is_dir(), "parent creates unique call directory")
    raw = arguments.input.read_bytes()
    require(len(raw) <= 8192, "native artificial input cap")
    require(0 <= arguments.output_length <= 8192 and 0 <= arguments.workspace_length <= 1,
            "native artificial buffer cap")
    require(not arguments.library.is_symlink() and sha(arguments.library) == arguments.library_sha256,
            "compiled library identity")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    source_buffer, source_pointer, source_before = guarded(raw)
    output_buffer, output_pointer, output_before = guarded(b"\xa5" * arguments.output_length)
    work_buffer, work_pointer, work_before = guarded(b"\x7b" * arguments.workspace_length)
    library = ctypes.CDLL(str(arguments.library.resolve()))
    entry = library.f0
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
    entry.restype = ctypes.c_uint32
    write_json(evidence / "F0_BEGIN.json", {
        "schema": "hepta.learn.a1.native-intent.v1", "pid": os.getpid(),
        "source_sha256": hashlib.sha256(raw).hexdigest(), "source_bytes": len(raw),
        "library_sha256": arguments.library_sha256, "ctypes_return": "c_uint32",
        "output_length": arguments.output_length, "workspace_length": arguments.workspace_length,
        "source_before_hex": source_before.hex(), "output_before_hex": output_before.hex(),
        "workspace_before_hex": work_before.hex(), "native_calls_planned_here": 1,
    })
    wall_start, cpu_start = time.perf_counter_ns(), time.process_time_ns()
    result = int(entry(source_pointer, len(raw), output_pointer, arguments.output_length,
                       work_pointer, arguments.workspace_length))
    cpu_ns, wall_ns = time.process_time_ns() - cpu_start, time.perf_counter_ns() - wall_start
    reply = {
        "schema": "hepta.learn.a1.native-reply.v1", "return_u32": result,
        "source_after_hex": bytes(source_buffer).hex(),
        "output_after_hex": bytes(output_buffer).hex(),
        "workspace_after_hex": bytes(work_buffer).hex(),
        "f0_wall_ns": wall_ns, "f0_cpu_ns": cpu_ns,
        "native_confirmed": 1, "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
    }
    write_json(evidence / "F0_RETURN.json", reply)
    require(sha(arguments.library) == arguments.library_sha256, "library changed during call")
    require(admit_source(source, arguments.source_manifest) == frozen, "source changed during call")
    print(json.dumps(reply, sort_keys=True, allow_nan=False))

if __name__ == "__main__":
    main()
