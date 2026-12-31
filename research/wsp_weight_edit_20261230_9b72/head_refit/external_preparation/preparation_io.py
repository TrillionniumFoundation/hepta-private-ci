"""Bounded, create-only preparation custody. This module imports no model."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import stat
import sys
import types


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def read_bound(path, pin, cap=134217728):
    path = Path(path)
    before = path.lstat()
    require(path.resolve() == path and stat.S_ISREG(before.st_mode)
            and before.st_size == pin["bytes"] <= cap, "bounded regular pinned file")
    raw = path.read_bytes()
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
            and len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "unchanged pinned bytes")
    return raw


def publish(path, raw):
    path = Path(path)
    require(path.is_absolute() and path.parent.resolve() == path.parent and type(raw) is bytes, "fixed regular publication parent")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as f:
            f.write(raw); f.flush(); os.fsync(fd)
    finally:
        os.close(fd)
    parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)
    require(path.read_bytes() == raw, "published bytes read back")
    return {"file": path.name, "bytes": len(raw), "sha256": sha(raw)}


def verify_package(here, manifest_path, expected_sha):
    here = Path(here).resolve()
    manifest_path = Path(manifest_path)
    raw = manifest_path.read_bytes()
    require(manifest_path == here / "PREPARATION_PROTOCOL.declared.public.json" and sha(raw) == expected_sha,
            "fixed reviewed preparation protocol")
    protocol = json.loads(raw)
    require(protocol["schema"] == "hepta.speech-stage-e.preparation-protocol.v1"
            and protocol["task_directory"] == str(here), "preparation schema and execution root")
    source_bytes = {}
    for row in protocol["sources"]:
        require(Path(row["file"]).name == row["file"], "own source basename")
        source_bytes[row["file"]] = read_bound(here / row["file"], row, 1048576)
    plan = json.loads(source_bytes["SCIENTIFIC_PLAN.declared.public.json"])
    expected = plan["preprocessing"]
    require(platform.python_version() == expected["preparation_python"] and sys.byteorder == "little", "fixed preparation Python")
    for name in ("numpy", "scipy", "pyarrow"):
        require(importlib.metadata.version(name) == expected[name], "fixed preparation package " + name)
    qualification = json.loads(source_bytes["PREPROCESS_QUALIFICATION.public.json"])
    require(qualification["status"] == "PASS_PUBLIC_SYNTHETIC_FIXTURES_ONLY" and qualification["candidate_audio_decodes"] == 0,
            "completed data-free qualification")
    for row in qualification["sources"]:
        read_bound(row["path"], row)
    read_bound(here / "RESAMPLE_COEFFICIENTS.f64le", qualification["FIR"])
    require(json.loads(source_bytes["EXPOSURE_AUDIT.public.json"])["global_historical_nonexposure_proven"] is False,
            "honest incomplete-history boundary")
    return protocol, plan, source_bytes


def load_core(here, source_bytes):
    require("qualified_stage_e_preprocessor" not in sys.modules, "fresh qualified preprocessor")
    module = types.ModuleType("qualified_stage_e_preprocessor")
    module.__file__ = str(Path(here) / "preprocess_math.py")
    sys.modules[module.__name__] = module
    exec(compile(source_bytes["preprocess_math.py"], module.__file__, "exec"), module.__dict__)
    return module
