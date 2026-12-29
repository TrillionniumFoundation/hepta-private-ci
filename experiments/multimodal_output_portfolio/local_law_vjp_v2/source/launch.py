"""Single-process launcher. -I -B are mandatory at interpreter startup."""
import argparse
import hashlib
import importlib
import importlib.machinery
import json
import math
import os
from pathlib import Path
import runpy
import sys
import time
import traceback


def identity(path, budget=None):
    path = Path(path).resolve(strict=True)
    before = path.stat()
    if before.st_size > 33554432:
        raise ValueError("runtime file exceeds fixed 32MiB identity cap")
    if budget is not None and before.st_size > budget["remaining"]:
        raise ValueError("runtime snapshot exceeds fixed 64MiB identity cap")
    with path.open("rb") as handle:
        data = handle.read(before.st_size)
    after = path.stat()
    fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns")
    metadata = {key: getattr(before, key) for key in fields}
    if metadata != {key: getattr(after, key) for key in fields}:
        raise ValueError("runtime identity changed during read")
    if len(data) != before.st_size:
        raise ValueError("incomplete runtime identity read")
    if budget is not None:
        budget["remaining"] -= len(data)
    return {"path": str(path), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(), "metadata": metadata}


def math_library_mappings():
    """Bind the currently mapped Linux libpython/libm/libc implementation files."""
    if sys.platform != "linux":
        raise ValueError("builtin math route requires Linux process mappings")
    with open("/proc/self/maps", "rb") as handle:
        raw = handle.read(1048577)
    if len(raw) > 1048576:
        raise ValueError("runtime maps exceeds fixed 1MiB metadata cap")
    rows = []
    for line in raw.decode("utf-8").splitlines():
        fields = line.split(None, 5)
        if len(fields) != 6 or "x" not in fields[1]:
            continue
        mapped = fields[5]
        name = Path(mapped.removesuffix(" (deleted)")).name
        relevant = (name.startswith(("libpython", "libm.so", "libm-", "libmvec.so",
                                     "libmvec-", "libc.so", "libc-", "libc.musl-", "ld-musl-")))
        if not relevant:
            continue
        if not mapped.startswith("/") or "\\" in mapped or mapped.endswith(" (deleted)"):
            raise ValueError("unsupported mathematical runtime mapping path")
        actual = Path(mapped).resolve(strict=True)
        rows.append({"path": str(actual), "mapped_path": mapped,
                     "permissions": fields[1], "offset": fields[2],
                     "device": fields[3], "inode": fields[4]})
    return sorted(rows, key=lambda row: (row["path"], row["offset"], row["permissions"]))


def runtime_snapshot():
    budget = {"remaining": 67108864}
    python = identity(sys.executable, budget)
    math_file = getattr(math, "__file__", None)
    spec = getattr(math, "__spec__", None)
    if math_file is not None:
        math_identity = identity(math_file, budget)
        linkage = {"kind": "file", "spec_origin": getattr(spec, "origin", None)}
    else:
        if ("math" not in sys.builtin_module_names or spec is None
                or spec.origin != "built-in"
                or spec.loader is not importlib.machinery.BuiltinImporter):
            raise ValueError("math without __file__ must be the declared built-in module")
        process_executable = str(Path("/proc/self/exe").resolve(strict=True))
        if process_executable != python["path"]:
            raise ValueError("sys.executable does not bind the actual process executable")
        mappings = math_library_mappings()
        libraries = [identity(path, budget) for path in sorted({r["path"] for r in mappings})
                     if path != python["path"]]
        bound = {row["path"]: row for row in [python]+libraries}
        for mapping in mappings:
            metadata = bound[mapping["path"]]["metadata"]
            device = tuple(int(part, 16) for part in mapping["device"].split(":"))
            if (int(mapping["inode"]) != metadata["st_ino"]
                    or device != (os.major(metadata["st_dev"]), os.minor(metadata["st_dev"]))):
                raise ValueError("mapped mathematical library does not match its file identity")
        math_identity = {"kind": "built-in", "module_name": math.__name__,
                         "builtin_declared": True, "spec_origin": spec.origin,
                         "loader": "importlib.machinery.BuiltinImporter",
                         "process_executable": process_executable,
                         "mathematical_library_mappings": mappings,
                         "mathematical_libraries": libraries}
        linkage = {"kind": "built-in", "builtin_module_names": list(sys.builtin_module_names)}
    return {"python": python, "math": math_identity, "version": sys.version,
            "math_linkage": linkage,
            "identity_read_bytes": 67108864-budget["remaining"]}


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError("require interpreter -I -B from startup")
    if sys.float_info.radix != 2 or sys.float_info.mant_dig != 53 or sys.float_info.max_exp != 1024:
        raise ValueError("binary64 CPython float ABI required")
    root = Path(__file__).resolve().parent
    raw = Path(args.source_freeze).read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.source_freeze_sha256:
        raise ValueError("launcher source freeze mismatch")
    freeze = json.loads(raw)
    for item in freeze["runtime_files"]:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("nonlocal source path")
        path = root/relative
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to(root):
            raise ValueError("source path escape")
        data = path.read_bytes()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("launcher source bytes mismatch")
    runtime_before = runtime_snapshot()
    print(json.dumps({"phase": "launcher_ready", "source_freeze": args.source_freeze_sha256,
                      "runtime_before": runtime_before, "module_attempts": 0}, sort_keys=True), flush=True)
    sys.path.insert(0, str(root))
    importlib.invalidate_caches()
    began = time.monotonic()
    error = None
    cleanup = []
    code = 0
    try:
        print(json.dumps({"phase": "module_begin", "module_attempts": 1}), flush=True)
        runpy.run_module("law_qualification.run", run_name="__main__", alter_sys=True)
    except SystemExit as caught:
        code = caught.code if type(caught.code) is int else 1
    except BaseException as caught:
        error = {"type": type(caught).__name__, "message": str(caught)}
        error["traceback"] = traceback.format_exception(type(caught), caught, caught.__traceback__)
        code = 1
    runtime_after = None
    try:
        runtime_after = runtime_snapshot()
        if runtime_before != runtime_after:
            raise ValueError("runtime changed during single qualification")
    except BaseException as caught:
        cleanup.append({"type": type(caught).__name__, "message": str(caught),
                        "where": "runtime_after"})
        code = 1
    print(json.dumps({"phase": "launcher_complete", "module_attempts": 1,
                      "exit_code": code, "first_error": error, "cleanup_errors": cleanup,
                      "runtime_before": runtime_before, "runtime_after": runtime_after,
                      "elapsed_seconds": time.monotonic()-began}, sort_keys=True), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
