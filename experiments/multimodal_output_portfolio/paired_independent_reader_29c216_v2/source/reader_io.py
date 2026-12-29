"""Lossless saved-data I/O. Recovery v2 new source; no model imports."""
from pathlib import Path
import hashlib
import json
import os
import re

def require(condition, message):
    if type(condition) is not bool or not condition:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode("utf8")

def decode(raw, cap=128 << 20):
    require(type(raw) is bytes and 0 < len(raw) <= cap, "bounded full JSON bytes")
    def unique(items):
        result = {}
        for key, value in items:
            if key in result: raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def reject(word): raise ValueError("nonfinite JSON token " + word)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)

def exact(left, right):
    return encoded(left) == encoded(right)

def stat_identity(path):
    value = path.stat()
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)

def read(path, expected=None, cap=128 << 20):
    path = Path(path)
    require(path.is_absolute() and path.is_file() and not path.is_symlink(), "regular absolute original")
    before = stat_identity(path)
    require(0 <= before[2] <= cap, "original byte bound")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
        require(len(raw) <= cap and stream.read(1) == b"", "full original EOF")
    require(before == stat_identity(path) and len(raw) == before[2], "unchanged original")
    if expected is not None:
        require(pin(raw) == {k: expected[k] for k in ("bytes", "sha256")}, "original size and SHA")
    return raw

def write_new(path, raw):
    path = Path(path)
    require(type(raw) is bytes, "output exact bytes")
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try: os.fsync(fd)
    finally: os.close(fd)
    require(path.read_bytes() == raw, "new output full readback")
    return pin(raw)

def tool_object(raw):
    obj = decode(raw)
    if type(obj) is dict and "content" in obj and "contract_version" not in obj:
        require(obj.get("isError") is not True and type(obj["content"]) is list, "tool success envelope")
        parts = [x["text"] for x in obj["content"] if type(x) is dict and x.get("type") == "text"]
        require(bool(parts) and all(type(x) is str for x in parts), "original text envelope")
        obj = decode("\n".join(parts).encode("utf8"))
    require(type(obj) is dict, "saved object")
    return obj

def decimal_u64(value):
    require(type(value) is str and re.fullmatch(r"0|[1-9][0-9]*", value) is not None,
            "canonical decimal u64 string")
    number = int(value)
    require(number < 1 << 64, "u64 range")
    return number
