"""Execute the native FD object emitter against a separately generated GNU oracle."""
import argparse
from collections import Counter
import ctypes
import hashlib
import json
from pathlib import Path
import resource
import struct
import time

GUARD = bytes([0xC3]) * 32
INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
LIMITS = {"cpu_seconds": 10, "address_space_bytes": 256 << 20,
          "stack_bytes": 8 << 20, "file_size_bytes": 16 << 20,
          "open_files": 32, "core_bytes": 0}
ORACLES = {
    "fd_transfer": (1168, "2f16b76d980a6172d33b671a8a62f89045ba7c9d7219ce7d8b3dffaa9d681159"),
    "fd_sync": (944, "b5cb5c74a95f99aaf1d693bb5a8989c72786288e9de975aa7709920302f431e8"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bounded():
    for kind, value in ((resource.RLIMIT_CPU, LIMITS["cpu_seconds"]),
                        (resource.RLIMIT_AS, LIMITS["address_space_bytes"]),
                        (resource.RLIMIT_STACK, LIMITS["stack_bytes"]),
                        (resource.RLIMIT_FSIZE, LIMITS["file_size_bytes"]),
                        (resource.RLIMIT_NOFILE, LIMITS["open_files"]),
                        (resource.RLIMIT_CORE, 0)):
        resource.setrlimit(kind, (value, value))
        if resource.getrlimit(kind) != (value, value):
            raise RuntimeError("effective resource limit mismatch")
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(4, 0, 0, 0, 0) != 0 or libc.prctl(3, 0, 0, 0, 0) != 0:
        raise RuntimeError("nondumpable process required")
    return {"limits": LIMITS, "dumpable": 0}


def call_buffer(raw):
    data = GUARD + raw + GUARD
    allocation = ctypes.create_string_buffer(data, len(data))
    return allocation, ctypes.addressof(allocation) + len(GUARD), data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel", type=Path, required=True)
    parser.add_argument("--oracle", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--module", choices=ORACLES, default="fd_transfer")
    args = parser.parse_args()
    output_bytes, oracle_sha256 = ORACLES[args.module]
    kernel_bytes = args.kernel.read_bytes()
    oracle_bytes = args.oracle.read_bytes()
    if len(oracle_bytes) != output_bytes or sha(oracle_bytes) != oracle_sha256:
        raise ValueError("the independent assembler oracle differs from the original profile")
    effective = bounded()
    library = ctypes.CDLL(str(args.kernel.resolve()), mode=2)
    function = library.f0
    function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
    function.restype = ctypes.c_uint64
    rows, counts = [], Counter()
    started = time.monotonic()

    def check(label, raw, capacity, wanted, expected=None, workspace=b""):
        source, sptr, source_before = call_buffer(raw)
        output, optr, output_before = call_buffer(bytes([0xA5]) * capacity)
        work, wptr, work_before = call_buffer(workspace)
        result = function(sptr, len(raw), optr, capacity, wptr, len(workspace))
        actual = output.raw
        if source.raw != source_before or work.raw != work_before:
            raise AssertionError(label + ": input/workspace mutated")
        if actual[:32] != GUARD or actual[-32:] != GUARD:
            raise AssertionError(label + ": output guard changed")
        if result != wanted:
            raise AssertionError(label + ": unexpected result " + str(result))
        if expected is None:
            if actual != output_before:
                raise AssertionError(label + ": rejected call changed output")
        elif actual[32:32 + len(expected)] != expected or actual[32 + len(expected):-32] != output_before[32 + len(expected):-32]:
            raise AssertionError(label + ": object or untouched tail differs from the GNU oracle")
        counts[label.split("/", 1)[0]] += 1
        rows.append({"case": label, "result": result, "input_bytes": len(raw),
                     "output_capacity": capacity, "workspace_bytes": len(workspace),
                     "input_sha256": sha(raw), "output_sha256": sha(actual[32:-32]),
                     "canaries": "passed"})

    try:
        request = struct.pack("<QQ", 1, 0)
        for capacity in (output_bytes, output_bytes + 1, output_bytes + 23, 1 << 20):
            check("oracle/" + str(capacity), request, capacity, output_bytes, oracle_bytes)
        for capacity in range(output_bytes):
            check("short/" + str(capacity), request, capacity, SHORT)
        for length in range(16):
            check("truncated/" + str(length), request[:length], output_bytes, INVALID)
            check("invalid-priority/" + str(length), request[:length], 0, INVALID)
        for bit in range(128):
            bad = bytearray(request)
            bad[bit // 8] ^= 1 << (bit % 8)
            check("profile/" + str(bit), bad, output_bytes, INVALID)
            check("profile-priority/" + str(bit), bad, 0, INVALID)
        for suffix in (b"\0", b"\xff", bytes(8), bytes(4096)):
            check("trailing/" + sha(suffix)[:8], request + suffix, output_bytes, INVALID)
        for length in (1 << 20, (1 << 20) + 1):
            check("input-over-profile/" + str(length), bytes(length), output_bytes, INVALID)
        check("capacity-over-limit", request, (1 << 20) + 1, INVALID)
        check("workspace/one", request, output_bytes, INVALID, workspace=b"\x5a")
        check("workspace/short-output", request, 0, INVALID, workspace=b"\x5a")
        if args.kernel.read_bytes() != kernel_bytes or args.oracle.read_bytes() != oracle_bytes:
            raise AssertionError("kernel or independent oracle changed")
        receipt = {"schema": "codex.hia.native-fd-adapter-qualification.v1", "status": "passed", "module": args.module,
                   "kernel_sha256": sha(kernel_bytes), "oracle_sha256": sha(oracle_bytes),
                   "native_calls": len(rows), "counts": dict(counts), "rows": rows,
                   "effective": effective, "elapsed_seconds": time.monotonic() - started,
                   "gnu_oracle_in_worker": False, "production_integrated": False}
    except BaseException as error:
        receipt = {"status": "failed", "native_calls": len(rows), "rows": rows,
                   "error": type(error).__name__ + ": " + str(error), "effective": effective}
        raise
    finally:
        args.report.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": "passed", "native_calls": len(rows), "counts": dict(counts)}))


if __name__ == "__main__":
    main()
