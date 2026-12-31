"""Bounded qualification output and source identity reads."""
import hashlib
import json
import os
from pathlib import Path

CAP = 1_048_576
FILES = ("CASES.jsonl", "QUALIFICATION.json", "IDENTITIES.json", "RESOURCES.json")
BANK_SHA = "146a33b838aa7f639e7778a4d2f8e22a4e1c61116c4d8781cf15558be5db63b0"
LOCATIONS_SHA = "b8f4e2a78621226edcfa2caa7f0a8a5d95e109ed7655940a43929db5c3e2da77"
CORE_FREEZE_SHA = "95ad727b84bc586c01f09a036755ddae8ab3e62a325a417aa2d0bdac3e44dcd2"


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_pinned(path, expected_sha, expected_bytes=None):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > CAP:
        raise ValueError("bounded regular qualification input")
    raw = path.read_bytes()
    if digest(raw) != expected_sha or (expected_bytes is not None and len(raw) != expected_bytes):
        raise ValueError("qualification input identity")
    return raw


def identity(path):
    raw = Path(path).read_bytes()
    return dict(path=str(Path(path).resolve()), bytes=len(raw), sha256=digest(raw))


def source_identities(repo, freeze):
    root = Path(repo).resolve()
    rows = []
    for expected in freeze["sources"]:
        relative = Path(expected["canonical_path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("canonical source path")
        path = root / relative
        read_pinned(path, expected["sha256"], expected["bytes"])
        rows.append(identity(path))
    return rows


def save_json(output, name, value):
    if name not in FILES:
        raise ValueError("four declared output names")
    raw = encoded(value)
    if len(raw) > CAP:
        raise ValueError("qualification JSON exceeds one MiB")
    # Only this run's fresh output directory is writable. A failed write leaves
    # its original partial file; CASES.jsonl is the append-only outcome record.
    with (output/name).open("wb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short qualification JSON write")
        stream.flush()
        os.fsync(stream.fileno())


def append_case(output, record):
    raw = canonical(record) + b"\n"
    path = output / "CASES.jsonl"
    size = path.stat().st_size if path.exists() else 0
    if len(raw) > 65536 or size + len(raw) > CAP:
        raise ValueError("bounded 52-case journal")
    with path.open("ab") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short qualification journal write")
        stream.flush()
        os.fsync(stream.fileno())


