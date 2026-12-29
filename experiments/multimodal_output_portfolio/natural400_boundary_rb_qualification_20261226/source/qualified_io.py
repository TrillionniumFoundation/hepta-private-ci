"""Bounded create-only records, source admission and ordinary file hashing."""
from dataclasses import fields, is_dataclass
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import time

RAW_CAP = 16 * 1024 * 1024
FILE_CAP = 2 * 1024 * 1024
CONTROL_RESERVE = 131072
COOPERATIVE_SECONDS = 50.0


def plain(value):
    if type(value) is Fraction:
        return {"type": "Fraction", "numerator": str(value.numerator),
                "denominator": str(value.denominator)}
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float:
        return {"type": "F64", "hex": value.hex()}
    if is_dataclass(value):
        return {field.name: plain(getattr(value, field.name)) for field in fields(value)}
    if type(value) in (tuple, list):
        return [plain(item) for item in value]
    if type(value) is dict and all(type(key) is str for key in value):
        return {key: plain(item) for key, item in value.items()}
    raise TypeError("Explicit finite JSON value required")


def encode(value):
    return (json.dumps(plain(value), ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def write_all(fd, raw, account=None):
    offset = 0
    while offset < len(raw):
        count = os.write(fd, raw[offset:])
        if type(count) is not int or count <= 0 or count > len(raw) - offset:
            raise OSError("No valid write progress; actual prefix retained")
        offset += count
        if account is not None:
            account(count)
    return offset


def create_bytes(path, raw, account=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        write_all(fd, raw, account)
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != raw:
        raise OSError("Saved bytes differ on immediate readback")


def create_json(path, value):
    create_bytes(path, encode(value))


def digest(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def admit_source(source, expected):
    source = Path(source).resolve()
    raw = (source / "SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Expected complete source manifest differs")
    manifest = json.loads(raw)
    members = manifest["files"]
    actual = {path.name for path in source.iterdir()}
    if actual != set(members) | {"SOURCE_MANIFEST.json"}:
        raise ValueError("Unexpected/missing source members")
    for name, identity in members.items():
        if Path(name).name != name or name in ("", ".", ".."):
            raise ValueError("Source members must be single ordinary filenames")
        if digest(source / name) != identity:
            raise ValueError("Source member differs: " + name)
    return manifest


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(exist_ok=False)
        self.started = time.monotonic()
        self.logical_generated = 0
        self.physical_written = 0
        self.completed_files = 0
        self.events = 0
        self.last_attempt = None
        self.journal = os.open(self.root / "journal.jsonl",
                               os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)

    def _account(self, count):
        self.physical_written += count

    def check_time(self):
        if time.monotonic() - self.started > COOPERATIVE_SECONDS:
            raise TimeoutError("Fixed cooperative work deadline")

    def _admit(self, raw, name):
        self.logical_generated += len(raw)
        self.last_attempt = {"name": name, "bytes": len(raw),
                             "sha256": hashlib.sha256(raw).hexdigest()}
        if len(raw) > FILE_CAP or self.physical_written + len(raw) > RAW_CAP:
            raise RuntimeError("Fixed original-output byte cap")

    def put(self, name, value):
        if not name.endswith(".json") or ".." in Path(name).parts or Path(name).is_absolute():
            raise ValueError("Relative JSON output member required")
        raw = encode(value)
        self._admit(raw, name)
        create_bytes(self.root / name, raw, self._account)
        self.completed_files += 1

    def event(self, kind, name, **extra):
        raw = encode({"index": self.events, "kind": kind, "case": name, **extra})
        self._admit(raw, "journal.jsonl")
        write_all(self.journal, raw, self._account)
        os.fsync(self.journal)
        self.events += 1

    def close(self):
        if self.journal is not None:
            fd, self.journal = self.journal, None
            try:
                os.fsync(fd)
            finally:
                os.close(fd)

    def counters(self):
        return {"logical_json_bytes_generated": self.logical_generated,
                "physical_bytes_written": self.physical_written,
                "completed_json_files": self.completed_files, "journal_events": self.events,
                "last_attempt": self.last_attempt,
                "wall_seconds": time.monotonic() - self.started,
                "fraction_primitive_operations_counted": False}


def file_manifest(root):
    root = Path(root)
    return {"files": {str(path.relative_to(root)): digest(path)
                       for path in sorted(root.rglob("*"))
                       if path.is_file() and path != root / "FILE_MANIFEST.json"}}
