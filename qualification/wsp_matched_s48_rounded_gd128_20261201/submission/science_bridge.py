"""One source-bound bridge from unchanged 9bc owner to unchanged GD128 entry.

This file is installed as owner_source/run.py. It adds no child, numerical
operation, retry or candidate. Scientific status and transport status differ.
"""
import time
START = time.monotonic()
import fractions
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import stat
import sys
import traceback

ROOT = Path("/tmp/hepta_matched_s48_gd128_4cbd_v1")
GD_RUN_SHA = "61975083a55c9309ab82c8782297a05a7a4388b1b46fb4a89aa9c98777757f4a"
OWNER_SHA = "9bc0f7b69d57c948f9a05f4b87b1303016ec5897c9cfee61a377b69b664ba214"


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, cap, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
            raise ValueError("BRIDGE_REGULAR_FILE_LIMIT")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(cap + 1)
        after = os.fstat(fd)
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) > cap or any(getattr(before, k) != getattr(after, k) for k in keys):
            raise ValueError("BRIDGE_FILE_CHANGED")
        if expected is not None and pin(raw) != expected:
            raise ValueError("BRIDGE_WHOLE_FILE_PIN")
        return raw
    finally:
        os.close(fd)


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False) + "\n").encode()
    if len(raw) > 65536:
        raise ValueError("BRIDGE_RECEIPT_CAP")
    path = ROOT / "bridge" / name
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("BRIDGE_SHORT_WRITE")
        stream.flush(); os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if read(path, 65536) != raw:
        raise ValueError("BRIDGE_SAVED_BYTES")
    return pin(raw)


def main():
    protocol_path, protocol_sha, inputs, output = sys.argv[1:]
    if (Path(protocol_path) != ROOT / "owner_source" / "PROTOCOL.json"
            or Path(inputs) != ROOT / "INPUTS.json"
            or Path(output) != ROOT / "owner" / "science"):
        raise ValueError("BRIDGE_FIXED_PATHS")
    raw = read(protocol_path, 65536)
    if hashlib.sha256(raw).hexdigest() != protocol_sha:
        raise ValueError("BRIDGE_OWNER_PROTOCOL_SHA")
    owner_protocol = json.loads(raw)
    if owner_protocol["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY":
        raise ValueError("BRIDGE_UNFROZEN_OWNER")
    if hashlib.sha256(read(ROOT / "owner_source" / "owned_process.py", 65536)).hexdigest() != OWNER_SHA:
        raise ValueError("BRIDGE_ORIGINAL_OWNER")
    science = ROOT / "science_source"
    raw_science = read(science / "PROTOCOL.json", 65536,
                       owner_protocol["scientific_protocol"])
    p = json.loads(raw_science)
    if p["status"] != "FROZEN_FOR_ONE_ORIGINAL_ROUNDED_EXACT_GRADIENT_GD128":
        raise ValueError("BRIDGE_UNFROZEN_SCIENCE")
    if p["source_files"]["run.py"]["sha256"] != GD_RUN_SHA or len(p["source_files"]) != 9:
        raise ValueError("BRIDGE_UNCHANGED_GD_ENTRY")
    for name, expected in p["source_files"].items():
        if Path(name).name != name:
            raise ValueError("BRIDGE_FLAT_SCIENTIFIC_SOURCE")
        read(science / name, 65536, expected)
    if {"gd128_scientific_entry", "matched_gd128", "inner_primal", "input_binding"} & set(sys.modules):
        raise ValueError("BRIDGE_FOREIGN_SCIENTIFIC_PRELOAD")
    runtime = {
        "schema": "hepta-matched-gd128-python-observation-v1",
        "python": sys.version, "implementation": sys.implementation.name,
        "executable": sys.executable, "platform": sys.platform,
        "machine": platform.machine(), "byteorder": sys.byteorder,
        "affinity": sorted(os.sched_getaffinity(0)),
        "python_elf": pin(read(Path(sys.executable).resolve(), 33554432)),
        "fractions_source": pin(read(Path(fractions.__file__).resolve(), 262144)),
        "numeric_library_imports_requested": 0,
        "original_numeric_capsule_requalification_claimed": False,
        "pure_integer_rational_semantics_are_the_source_contract": True,
        "scientific_protocol": pin(raw_science),
        "body_wall_origin": "unchanged scientific run module import",
        "child_self_cpu_includes_bridge": True,
        "whole_external_clock_includes_bridge": True,
    }
    save("PYTHON_BEFORE.json", runtime)
    outcome = {"status": "FAILED", "entry_started": False, "entry_returned": False,
               "scientific_protocol": pin(raw_science), "no_automatic_retry": True}
    saved_argv = sys.argv
    try:
        if (not sys.dont_write_bytecode or len(os.sched_getaffinity(0)) != 1
                or sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 13)
                or sys.platform != "linux" or platform.machine() != "x86_64"
                or sys.byteorder != "little"):
            raise ValueError("BRIDGE_PREDECLARED_PYTHON_DOMAIN")
        if (resource.getrlimit(resource.RLIMIT_CPU) != (120, 125)
                or resource.getrlimit(resource.RLIMIT_AS) != (2147483648, 2147483648)
                or resource.getrlimit(resource.RLIMIT_FSIZE) != (33554432, 33554432)):
            raise ValueError("BRIDGE_ORIGINAL_OWNER_CHILD_LIMITS")
        spec = importlib.util.spec_from_file_location("gd128_scientific_entry", science / "run.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        if Path(module.__file__).resolve() != science / "run.py":
            raise ValueError("BRIDGE_SCIENTIFIC_ENTRY_ORIGIN")
        sys.argv = [str(science / "run.py"), str(science / "PROTOCOL.json"),
                    pin(raw_science)["sha256"], inputs, output]
        outcome["entry_started"] = True
        module.main()
        outcome.update(entry_returned=True, status="RETURNED")
        return 0
    except BaseException as exc:
        outcome["error"] = {"type": type(exc).__name__, "message": str(exc)[:2048]}
        outcome["traceback"] = traceback.format_exc()[:32768]
        raise
    finally:
        sys.argv = saved_argv
        outcome.update(child_self_cpu_before_final=time.process_time(),
                       bridge_wall_before_final=time.monotonic() - START,
                       final_write_and_exit_in_owner_wait4=True)
        save("BRIDGE_FINAL.json", outcome)


if __name__ == "__main__":
    raise SystemExit(main())
