"""Durable bounded artifacts and byte authentication; no model operations."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat

JOURNAL_LIMIT = 24 * 1024 * 1024
RECORD_LIMIT = 2 * 1024 * 1024

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def write_once(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(Path(path).parent)

def read_regular(path, expected=None, cap=1048576):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
            raise ValueError("bounded regular input: " + path.name)
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if len(raw) != before.st_size or any(getattr(before,k) != getattr(after,k) for k in fields):
        raise ValueError("input extent or identity changed: " + path.name)
    if expected is not None and pin(raw) != expected:
        raise ValueError("whole input identity: " + path.name)
    return raw

class Journal:
    def __init__(self, path):
        self.stream = Path(path).open("xb")
        sync_dir(Path(path).parent)
        self.np = None
        self.records = self.bytes = 0
        self.digest = hashlib.sha256()
        self.tail_confirmed = True

    def encode(self, obj):
        if isinstance(obj, bytes):
            return {"type": "original_bytes", **pin(obj),
                    "base64": base64.b64encode(obj).decode("ascii")}
        if self.np is not None and type(obj) is self.np.ndarray:
            raw = obj.tobytes(order="C")
            return {"type": "ndarray_words", "shape": list(obj.shape),
                    "dtype": obj.dtype.str, "serialization": "C", **pin(raw),
                    "base64": base64.b64encode(raw).decode("ascii")}
        if self.np is not None and isinstance(obj, self.np.generic):
            return self.encode(obj.item())
        if type(obj) is dict:
            if any(type(k) is not str for k in obj):
                raise ValueError("journal string keys")
            return {k: self.encode(v) for k, v in obj.items()}
        if type(obj) in (list, tuple):
            return [self.encode(v) for v in obj]
        if obj is None or type(obj) in (str, int, float, bool):
            return obj
        raise TypeError("unsupported journal type")

    def save(self, name, value):
        raw = json_bytes({"sequence": self.records, "name": name, "returned": self.encode(value)})
        if len(raw) > RECORD_LIMIT or self.bytes + len(raw) > JOURNAL_LIMIT:
            raise RuntimeError("fixed artifact cap")
        self.tail_confirmed = False
        self.stream.write(raw)
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.digest.update(raw)
        self.bytes += len(raw)
        self.records += 1
        self.tail_confirmed = True

    def prefix(self):
        return {"records_fsynced": self.records, "bytes_fsynced": self.bytes,
                "sha256_fsynced_prefix": self.digest.hexdigest(),
                "whole_file_may_have_unconfirmed_tail": not self.tail_confirmed}

    def close(self):
        self.stream.close()

def array_pin(value):
    return {"shape": list(value.shape), "dtype": value.dtype.str,
            "C_contiguous": bool(value.flags.c_contiguous), **pin(value.tobytes(order="C"))}
