"""Byte identity and safe paths; this module does not import or execute the ledger."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import sys

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[4]
SCHEMA = "hepta.adaptive-promotion.durable-ledger-source.v1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe_file(root, relative):
    rel = PurePosixPath(relative)
    if (not isinstance(relative, str) or rel.is_absolute() or not rel.parts
            or any(x in (".", "..") for x in rel.parts) or str(rel) != relative or "\\" in relative):
        raise ValueError("canonical relative source path required")
    path = root
    for part in rel.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("source symlink refused")
    mode = path.stat()
    if not stat.S_ISREG(mode.st_mode) or mode.st_nlink != 1:
        raise ValueError("regular single-link source required")
    return path


def runtime_identity():
    executable = Path(sys.executable).resolve(strict=True)
    return dict(executable=str(executable), executable_sha256=sha(executable.read_bytes()),
                python_version=sys.version, optimization=sys.flags.optimize)


def verify(expected_sha):
    if sys.flags.optimize != 0:
        raise ValueError("qualification assertions must be enabled")
    frozen_path = safe_file(HERE, "SOURCE_FREEZE.json")
    raw = frozen_path.read_bytes()
    if sha(raw) != expected_sha:
        raise ValueError("source freeze SHA mismatch")
    frozen = json.loads(raw)
    if frozen["schema"] != SCHEMA or frozen["runtime"] != runtime_identity():
        raise ValueError("source schema or frozen interpreter changed")
    entries = frozen["files"]
    if len({x["path"] for x in entries}) != len(entries):
        raise ValueError("duplicate source path")
    for item in entries:
        raw = safe_file(WORKSPACE, item["path"]).read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError("frozen source changed: " + item["path"])
    return frozen


def inventory(root, excluded=()):
    rows = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("evidence symlink refused")
        if path.is_dir():
            continue
        rel = path.relative_to(root).as_posix()
        if rel in excluded:
            continue
        mode = path.stat()
        if not stat.S_ISREG(mode.st_mode):
            raise ValueError("special evidence file refused")
        raw = path.read_bytes()
        rows.append(dict(path=rel, bytes=len(raw), sha256=sha(raw)))
    return rows


def write_json(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
        f.flush()
        import os
        os.fsync(f.fileno())
