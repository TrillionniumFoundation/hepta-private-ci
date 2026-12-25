"""Create-only, bounded evidence writes; no scientific imports."""
from hashlib import sha256
import json
import os
from pathlib import Path

MAX_FILE_BYTES = 512 * 1024


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def new_directory(path):
    path = Path(path)
    path.mkdir()
    sync_directory(path.parent)
    return path


def write_bytes(path, raw, *, limit=MAX_FILE_BYTES):
    if type(raw) is not bytes or len(raw) > limit:
        raise ValueError("Evidence must be bytes within its declared file bound")
    path = Path(path)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(path.parent)
    return pin(raw)


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    return write_bytes(path, raw)


def error_record(error):
    return {"type": type(error).__name__, "message": str(error)}
