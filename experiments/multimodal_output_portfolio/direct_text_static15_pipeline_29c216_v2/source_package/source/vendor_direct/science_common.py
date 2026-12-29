"""Single isolated MM4 live-vector qualification; original studies are read-only.

Checks a declared smooth, target-free terminal. This is not hard media quality,
an optimization trial, or a foundation encoder run. Every perturbed point
regenerates its physical/output graph and obtains fresh native contexts.
"""
from pathlib import Path
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
import os
import resource
import shutil
import sys
import time
import traceback
import zipfile

OLD_SOURCE_SHA = "128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0"
PUBLIC_BINDING_SHA = "170f1026b7e7536d9c94f4845b9f505fbb830b0cc36dae12658a37cf2b9aae2d"
STEPS = (2.0 ** -12, 2.0 ** -13)
ABS_TOL, REL_TOL = 5e-9, 2e-4


def raw_pin(path, cap=16 << 20):
    path = Path(path)
    before = path.stat()
    if path.is_symlink() or not path.is_file() or before.st_nlink != 1 or before.st_size > cap:
        raise ValueError("Bounded regular single-link actual file")
    raw = path.read_bytes()
    after = path.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError("Input changed during read")
    return raw, {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def stream_pin(path, cap):
    path = Path(path)
    before = path.stat()
    if path.is_symlink() or not path.is_file() or before.st_nlink != 1 or before.st_size > cap:
        raise ValueError("Bounded regular single-link archive")
    count, digest = 0, hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            count += len(chunk)
            digest.update(chunk)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError("Archive changed during streaming readback")
    if count != before.st_size:
        raise ValueError("Incomplete archive readback")
    return {"bytes": count, "sha256": digest.hexdigest()}


def save(path, value):
    raw = canonical(value)
    with Path(path).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if Path(path).read_bytes() != raw:
        raise ValueError("Complete original write/readback")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def check_sources(root, expected):
    raw, pin = raw_pin(root / "SOURCE_MANIFEST.json")
    if pin["sha256"] != expected:
        raise ValueError("Frozen source manifest differs")
    value = json.loads(raw)
    for name, target in value["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Confined source member")
        if raw_pin(root / name)[1] != target:
            raise ValueError("Source member changed: " + name)
    return pin

