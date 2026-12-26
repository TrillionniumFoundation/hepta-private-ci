"""Persistent evidence primitives; no model computation."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_pin(path):
    path = Path(path)
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"bytes": path.stat().st_size, "sha256": digest}


def checked(item):
    path = Path(item["path"])
    need(path.is_file() and not path.is_symlink(), "regular frozen input")
    raw = path.read_bytes()
    need(pin(raw) == {k: item[k] for k in ("bytes", "sha256")}, "input identity " + str(path))
    return raw


def sync_dir(path):
    descriptor = os.open(str(path), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def write(path, raw):
    path = Path(path)
    need(len(raw) <= (16 << 20), "per artifact output limit")
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    sync_dir(path.parent)
    need(path.read_bytes() == raw, "complete persisted artifact readback")
    return {"name": path.name, **pin(raw)}


def save(path, value):
    return write(path, encoded(value))


def event(path, kind, **fields):
    path = Path(path)
    raw = encoded({"event": kind, "monotonic_seconds": time.monotonic(), **fields})
    need(len(raw) <= 65536, "bounded complete event")
    existed = path.exists()
    need((path.stat().st_size if existed else 0) + len(raw) <= (8 << 20), "bounded event journal")
    with path.open("ab") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if not existed:
        sync_dir(path.parent)


def source_binding(protocol):
    source = Path(__file__).resolve().parent
    need({x.name for x in source.glob("*.py")} == set(protocol["source_pins"]), "complete source closure")
    for name, item in protocol["source_pins"].items():
        checked({"path": str(source / name), **item})


def protocol_binding(path, expected_sha, *, require_review):
    need(__debug__ and sys.flags.optimize == 0, "assert-enabled interpreter required")
    raw = Path(path).read_bytes()
    need(pin(raw)["sha256"] == expected_sha, "frozen protocol SHA")
    protocol = json.loads(raw)
    need(protocol["automatic_retry"] is False, "one-shot protocol")
    if require_review:
        need(protocol["review_complete"] is True, "independent review required before science")
    source_binding(protocol)
    return protocol, raw
