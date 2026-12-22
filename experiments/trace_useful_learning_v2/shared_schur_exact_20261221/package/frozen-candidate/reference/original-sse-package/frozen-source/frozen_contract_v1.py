"""Read-only source/runtime checks shared by the unexecuted scientific entry points."""
from __future__ import annotations

import ast
import fractions
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import struct
import sys
import zipfile
import zlib
import _struct

HERE = Path(__file__).resolve().parent
EXPERIMENT_ID = "hepta-p15-gain-floor-sse-round0-d01ae8c518bc-v1"
OUTPUT = HERE / "execution-v1"
CPU_SECONDS = 180
WALL_SECONDS = 240
ADDRESS_SPACE_BYTES = 512 * 1024 * 1024
OUTPUT_LIMIT = 16 * 1024 * 1024
CONTROL_RESERVE = 65536
MIN_FREE_DISK = 128 * 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_pin(path):
    p = Path(path).resolve()
    data = p.read_bytes()
    return {"path": str(p), "bytes": len(data), "sha256": sha(data)}


def runtime_identity():
    modules = {}
    for module in (fractions, zipfile, struct, ast, json, resource, math, _struct, zlib):
        path = getattr(module, "__file__", None)
        if path and Path(path).is_file():
            modules[module.__name__] = file_pin(path)
        else:
            modules[module.__name__] = {
                "origin": getattr(module.__spec__, "origin", None),
                "built_in": True,
            }
    return {
        "python": sys.version,
        "executable": file_pin(sys.executable),
        "implementation": sys.implementation.name,
        "cache_tag": sys.implementation.cache_tag,
        "machine": platform.machine(),
        "system": platform.system(),
        "byteorder": sys.byteorder,
        "float_mant_dig": sys.float_info.mant_dig,
        "int_max_str_digits": sys.get_int_max_str_digits(),
        "module_pins": modules,
    }


def verify_runtime():
    expected = json.loads((HERE / "RUNTIME_PINNED.json").read_text("utf-8"))
    actual = runtime_identity()
    if actual != expected["identity"]:
        raise RuntimeError("frozen runtime identity mismatch")
    if os.environ.get("PYTHONHASHSEED") != "0":
        raise RuntimeError("PYTHONHASHSEED must be exactly 0")
    return actual


def verify_freeze(expected_sha, allow_execution):
    data = (HERE / "FREEZE.json").read_bytes()
    if sha(data) != expected_sha:
        raise RuntimeError("FREEZE SHA mismatch")
    frozen = json.loads(data)
    if frozen["experiment_id"] != EXPERIMENT_ID:
        raise RuntimeError("experiment identity mismatch")
    records = frozen["files"]
    expected = {}
    for item in records:
        rel = item["path"]
        part = Path(rel)
        if part.is_absolute() or ".." in part.parts or rel in expected:
            raise RuntimeError("invalid or duplicate frozen path")
        path = HERE / part
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("frozen member is not an original regular file")
        raw = path.read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise RuntimeError("frozen member changed: " + rel)
        expected[rel] = item
    actual = set()
    for path in HERE.rglob("*"):
        rel = path.relative_to(HERE)
        if rel.parts[0] == "execution-v1":
            if not allow_execution:
                raise RuntimeError("one-shot output already exists")
            continue
        if path.is_symlink():
            raise RuntimeError("symlink in frozen source")
        if path.is_file():
            actual.add(rel.as_posix())
    if actual != set(expected) | {"FREEZE.json"}:
        raise RuntimeError("frozen source inventory differs")
    return expected


def verified_read(rel, pins):
    item = pins[rel]
    path = HERE / rel
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("input is not a regular source file")
    data = path.read_bytes()
    if len(data) != item["bytes"] or sha(data) != item["sha256"]:
        raise RuntimeError("input changed before decoding: " + rel)
    return data


def output_files():
    if not OUTPUT.exists():
        return []
    return sorted(p for p in OUTPUT.rglob("*") if p.is_file())


def output_size():
    return sum(p.stat().st_size for p in output_files())


def output_manifest():
    return [
        {"path": p.relative_to(OUTPUT).as_posix(),
         "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
        for p in output_files()
    ]
