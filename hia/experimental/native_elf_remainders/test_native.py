"""Call only the native ELF transforms; GNU oracle generation is a separate process."""
import argparse
from collections import Counter
import ctypes
import hashlib
import json
from pathlib import Path
import resource
import time

GUARD = bytes([0xC3]) * 32
INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
LIMITS = {"cpu_seconds": 10, "address_space_bytes": 256 << 20,
          "stack_bytes": 8 << 20, "file_size_bytes": 16 << 20,
          "open_files": 32, "core_bytes": 0}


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
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kernel", type=Path, required=True)
    p.add_argument("--name", choices=("fd_rename", "launcher_text"), required=True)
    p.add_argument("--fixtures", type=Path, required=True)
    p.add_argument("--report", type=Path, required=True)
    args = p.parse_args()
    kernel_bytes = args.kernel.read_bytes()
    oracle_bytes = (args.fixtures / "oracles.json").read_bytes()
    oracle = json.loads(oracle_bytes)
    profile = oracle["profiles"][args.name]
    original = (args.fixtures / args.name / "original.o").read_bytes()
    expected_original = (args.fixtures / args.name / "original.expected").read_bytes()
    effective = bounded()
    library = ctypes.CDLL(str(args.kernel.resolve()), mode=2)
    function = library.f0
    function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
    function.restype = ctypes.c_uint64
    rows = []
    started = time.monotonic()
    counts = Counter()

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
            raise AssertionError(label + ": result " + str(result) + " expected " + str(wanted))
        if expected is None:
            if actual != output_before:
                raise AssertionError(label + ": rejected call changed output")
        elif actual[32:32 + len(expected)] != expected or actual[32 + len(expected):-32] != output_before[32 + len(expected):-32]:
            raise AssertionError(label + ": output/tail differs from independent GNU oracle")
        counts[label.split("/", 1)[0]] += 1
        rows.append({"case": label, "result": result, "input_bytes": len(raw),
                     "output_capacity": capacity, "workspace_bytes": len(workspace),
                     "input_sha256": sha(raw), "output_sha256": sha(actual[32:-32]),
                     "canaries": "passed"})

    try:
        needed = profile["output_bytes"]
        for row in profile["cases"]:
            raw = (args.fixtures / args.name / row["input"]).read_bytes()
            expected = (args.fixtures / args.name / row["expected"]).read_bytes()
            if sha(raw) != row["input_sha256"] or sha(expected) != row["expected_sha256"]:
                raise AssertionError("oracle input/output custody changed")
            check("oracle/" + row["case"], raw, needed + 23, needed, expected)
        for offset in range(len(original)):
            if 64 <= offset < (371 if args.name == "fd_rename" else 308):
                if not (args.name == "fd_rename" and 202 <= offset < 207):
                    continue
            bad = bytearray(original)
            bad[offset] ^= 1
            check("metadata/" + str(offset), bad, needed + 13, INVALID)
        for length in range(len(original)):
            check("truncated/" + str(length), original[:length], needed, INVALID)
        for length in range(needed):
            check("short/" + str(length), original, length, SHORT)
        for suffix in (b"\0", b"\xff", bytes(8), bytes(4096)):
            check("trailing/" + str(len(suffix)) + "-" + sha(suffix)[:8], original + suffix, needed, INVALID)
        for capacity in (needed, needed + 1, 1 << 20):
            check("capacity/" + str(capacity), original, capacity, needed, expected_original)
        for capacity in (0, needed - 1, needed):
            check("invalid-priority/" + str(capacity), original[:-1], capacity, INVALID)
        check("capacity-over-limit", original, (1 << 20) + 1, INVALID)
        for length in (1 << 20, (1 << 20) + 1):
            check("input-over-profile/" + str(length), original + bytes(length - len(original)), needed, INVALID)
        check("workspace/one", original, needed, INVALID, workspace=b"\x5a")
        check("workspace/short-output", original, 0, INVALID, workspace=b"\x5a")
        other = "launcher_text" if args.name == "fd_rename" else "fd_rename"
        check("cross-profile", (args.fixtures / other / "original.o").read_bytes(), needed, INVALID)
        if args.kernel.read_bytes() != kernel_bytes or (args.fixtures / "oracles.json").read_bytes() != oracle_bytes:
            raise AssertionError("kernel or oracle catalogue changed")
        receipt = {"schema": "codex.hia.elf-remainders-native-qualification.v1", "status": "passed",
                   "name": args.name, "kernel_sha256": sha(kernel_bytes), "oracle_sha256": sha(oracle_bytes),
                   "native_calls": len(rows), "counts": dict(counts), "rows": rows,
                   "effective": effective, "elapsed_seconds": time.monotonic() - started,
                   "resource_usage": {"user_seconds": resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                                      "system_seconds": resource.getrusage(resource.RUSAGE_SELF).ru_stime},
                   "gnu_oracle_in_worker": False, "production_integrated": False}
    except BaseException as error:
        receipt = {"status": "failed", "name": args.name, "native_calls": len(rows), "rows": rows,
                   "error": type(error).__name__ + ": " + str(error), "effective": effective}
        raise
    finally:
        args.report.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": "passed", "name": args.name, "native_calls": len(rows), "counts": dict(counts)}))


if __name__ == "__main__":
    main()
