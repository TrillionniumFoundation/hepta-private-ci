"""Bounded immutable records for the private policy-cell trial."""
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import numpy as np


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bound(path, expected, limit=32 << 20):
    with Path(path).open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit or digest(raw) != expected:
        raise ValueError("bounded source bytes differ")
    return raw


def array_hash(array, dtype="<f8"):
    return digest(np.ascontiguousarray(array, dtype=dtype).tobytes())


def arrays(path, expected):
    return np.load(io.BytesIO(bound(path, expected)), allow_pickle=False)


def sync(path):
    with Path(path).open("rb") as stream:
        os.fsync(stream.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def encode(value):
    if isinstance(value, Fraction):
        return dict(numerator=str(value.numerator), denominator=str(value.denominator))
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def save(path, value):
    raw = json.dumps(value, default=encode, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode() + b"\n"
    if len(raw) > 32 << 20:
        raise ValueError("record exceeds fixed file cap")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync(path)
    return dict(bytes=len(raw), sha256=digest(raw))


def save_arrays(path, **values):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **values)
        stream.flush()
        os.fsync(stream.fileno())
    sync(path)
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=digest(raw))
