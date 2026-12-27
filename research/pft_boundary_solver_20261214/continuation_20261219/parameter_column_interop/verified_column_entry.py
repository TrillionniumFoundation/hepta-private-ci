"""Verify the entire registered executable closure before numerical imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import types

FILES = {"PROTOCOL.json", "EXECUTION_PROTOCOL.json", "column_reference.py", "column_wire.py",
         "column_worker.py", "column_inputs.py", "column_coordinate.py", "build_column_task.py",
         "column_admission.py", "column_cloud.py", "supervise_columns.py",
         "verified_column_entry.py", "qualified_v7_supervise.py"}
CHAINS = {
    "supervise_columns.py": ["column_wire", "qualified_v7_supervise", "column_admission", "column_cloud"],
    "column_coordinate.py": ["column_wire", "column_reference", "column_inputs"],
    "column_worker.py": ["column_wire", "column_reference"],
    "build_column_task.py": ["column_wire"],
}


def read_exact(path, limit=262144):
    if path.is_symlink() or any(p.is_symlink() for p in path.parents):
        raise ValueError("source_symlink")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > limit:
            raise ValueError("source_extent")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError("source_changed")
        return raw
    finally:
        os.close(fd)


def admit(root, expected):
    root = Path(root)
    if not root.is_absolute() or ".." in root.parts:
        raise ValueError("source_root_path")
    raw = read_exact(root / "EXECUTION_SOURCE_FREEZE.json")
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("execution_freeze_mismatch")
    manifest = json.loads(raw)
    if manifest.get("schema") != "pft.parameter-column.execution-source-freeze.v1" or set(manifest["files"]) != FILES:
        raise ValueError("execution_source_set")
    sources = {}
    for name, digest in manifest["files"].items():
        sources[name] = read_exact(root / name)
        if hashlib.sha256(sources[name]).hexdigest() != digest:
            raise ValueError("execution_source_mismatch_" + name)
    return manifest, sources


def load(name, raw, filename):
    if name in sys.modules:
        raise ValueError("unexpected_preloaded_module_" + name)
    module = types.ModuleType(name)
    module.__file__ = str(filename)
    sys.modules[name] = module
    exec(compile(raw, str(filename), "exec"), module.__dict__)
    return module


def main(argv=None):
    started, cpu = time.monotonic(), time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--script", choices=tuple(CHAINS), required=True)
    parser.add_argument("arguments", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    root = Path(args.source_root)
    manifest, sources = admit(root, args.source_freeze_sha256)
    sys._pft_column_source_admission = {"source_root": str(root), "manifest": manifest,
        "freeze_sha256": args.source_freeze_sha256, "started": started, "cpu_started": cpu,
        "execution_protocol": json.loads(sources["EXECUTION_PROTOCOL.json"]),
        "design_protocol": json.loads(sources["PROTOCOL.json"]),
        "all_sources_verified_before_numpy": True}
    for name in CHAINS[args.script]:
        load(name, sources[name + ".py"], root / (name + ".py"))
    entry = load("_pft_column_selected_entry", sources[args.script], root / args.script)
    arguments = args.arguments[1:] if args.arguments[:1] == ["--"] else args.arguments
    return entry.main(arguments)


if __name__ == "__main__":
    raise SystemExit(main())
