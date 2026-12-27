"""Bounded, create-only original retention; no model or interval arithmetic."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import stat

RAW_CAP = 8 * 1024 * 1024
TOTAL_OUTPUT_CAP = 32 * 1024 * 1024


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field: " + key)
        result[key] = value
    return result


def load_json(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(
                          ValueError("nonfinite JSON token: " + value)))


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_regular(path, cap=RAW_CAP):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
            raise ValueError("bounded regular input required: " + str(path))
        parts = []
        size = 0
        while True:
            part = os.read(fd, min(65536, cap + 1 - size))
            if not part:
                break
            parts.append(part)
            size += len(part)
            if size > cap:
                raise ValueError("input grew beyond cap")
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if any(getattr(before, f) != getattr(after, f) for f in fields):
            raise ValueError("input changed during read")
        raw = b"".join(parts)
        if len(raw) != after.st_size:
            raise ValueError("incomplete input read")
        return raw
    finally:
        os.close(fd)


def project(value):
    """Explicit projection; tuple and interval types are retained, not guessed."""
    if type(value) is Fraction:
        return {"type": "Fraction", "numerator": str(value.numerator),
                "denominator": str(value.denominator)}
    if type(value).__module__ == "_b2_strict_ce" and type(value).__name__ == "Interval":
        return {"type": "strict.Interval", "lo": project(value.lo),
                "hi": project(value.hi)}
    if type(value) is tuple:
        return {"type": "tuple", "items": [project(x) for x in value]}
    if type(value) is list:
        return [project(x) for x in value]
    if type(value) is dict:
        if any(type(k) is not str for k in value):
            raise TypeError("explicit string keys only")
        return {k: project(v) for k, v in value.items()}
    if value is None or type(value) in (str, bool, int, float):
        return value
    raise TypeError("unregistered retained value: " + type(value).__name__)


class Retainer:
    def __init__(self, output):
        self.root = Path(output)
        if not self.root.is_dir():
            raise ValueError("outer-created output directory required")
        self.bytes_written = 0
        self.files = []

    def raw(self, name, raw):
        if (type(name) is not str or Path(name).name != name
                or type(raw) is not bytes or len(raw) > RAW_CAP):
            raise ValueError("bounded single output name and bytes required")
        if self.bytes_written + len(raw) > TOTAL_OUTPUT_CAP:
            raise ValueError("retained output budget exhausted")
        path = self.root / name
        with path.open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        actual = read_regular(path)
        if actual != raw:
            raise ValueError("retained original readback mismatch")
        item = {"name": name, **identity(raw)}
        self.files.append(item)
        self.bytes_written += len(raw)
        return item

    def json(self, name, value):
        raw = (json.dumps(project(value), indent=2, sort_keys=True,
                          ensure_ascii=True, allow_nan=False) + "\n").encode()
        return self.raw(name, raw)
