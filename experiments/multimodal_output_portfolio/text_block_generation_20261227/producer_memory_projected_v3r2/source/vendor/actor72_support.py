"""New v2 bounded value identities and return-first call recording.

The unavailable v1 bytes are not claimed to have been recovered.  This module
does not implement a capability, an adversarial signature, or a model call.
"""
from fractions import Fraction
from hashlib import sha256
import math
import struct
import numpy as np

PROFILE = "ndu.actor72.cached-external-ce.v2"
MAX_NODES = 2_000_000
MAX_DEPTH = 48
MAX_ARRAY_BYTES = 16 << 20


def sha(value, label="SHA256"):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError(label + " must be a complete lowercase SHA256")
    return value


def finite(value, label="finite F64"):
    if type(value) is not float or not math.isfinite(value):
        raise TypeError(label)
    return value


def fraction(value, label="exact rational"):
    if (type(value) is not Fraction or value.numerator.bit_length() > 4096
            or value.denominator.bit_length() > 4096):
        raise TypeError(label + " bounded Fraction")
    return value


def array(value, shape, label, *, bound=None):
    if (type(value) is not np.ndarray or value.dtype.str != "<f8"
            or value.shape != shape or value.nbytes > MAX_ARRAY_BYTES
            or not np.isfinite(value).all()):
        raise ValueError(label + " exact finite little-endian F64 layout")
    if bound is not None and np.any(np.abs(value) > bound):
        raise ValueError(label + " bound")
    return value


def same_words(actual, expected, label):
    if (type(actual) is not np.ndarray or type(expected) is not np.ndarray
            or actual.dtype != expected.dtype or actual.shape != expected.shape
            or actual.tobytes(order="C") != expected.tobytes(order="C")):
        raise ValueError(label + " exact stored words differ")


def digest(value):
    """Typed, ordered and signed-zero-preserving provenance, without repr fallback."""
    h = sha256(b"ndu.actor72.typed-content.v2\0")
    count = 0
    active = set()

    def put(tag, raw):
        h.update(tag); h.update(len(raw).to_bytes(8, "big")); h.update(raw)

    def walk(x, depth):
        nonlocal count
        count += 1
        if count > MAX_NODES or depth > MAX_DEPTH:
            raise ValueError("Bounded identity traversal")
        t = type(x)
        if x is None:
            put(b"n", b"")
        elif t is bool:
            put(b"b", bytes((x,)))
        elif t is int:
            if x.bit_length() > 4096:
                raise ValueError("Identity integer exceeds 4096 bits")
            put(b"i", str(x).encode("ascii"))
        elif t is float:
            if math.isnan(x):
                raise ValueError("NaN identity")
            put(b"f", struct.pack("<d", x))
        elif t is Fraction:
            fraction(x); put(b"r", (str(x.numerator) + "/" + str(x.denominator)).encode("ascii"))
        elif t is str:
            raw = x.encode("utf-8")
            if len(raw) > 1 << 20:
                raise ValueError("Identity string cap")
            put(b"s", raw)
        elif t is bytes:
            if len(x) > 16 << 20:
                raise ValueError("Identity byte cap")
            put(b"y", x)
        elif t is np.ndarray:
            if x.dtype.hasobject or x.nbytes > MAX_ARRAY_BYTES:
                raise ValueError("Bounded primitive array identity")
            put(b"a", x.dtype.str.encode("ascii")); walk(tuple(x.shape), depth + 1)
            put(b"w", x.tobytes(order="C"))
        elif t in (tuple, list, dict):
            token = id(x)
            if token in active:
                raise ValueError("No cyclic identity graphs")
            active.add(token)
            put({tuple: b"t", list: b"l", dict: b"d"}[t], len(x).to_bytes(8, "big"))
            if t is dict:
                # Deliberately binds order, including tuple path keys.
                for k, v in x.items():
                    walk(k, depth + 1); walk(v, depth + 1)
            else:
                for v in x:
                    walk(v, depth + 1)
            active.remove(token)
        else:
            raise TypeError("Unsupported identity value: " + t.__name__)
    walk(value, 0)
    return h.hexdigest()


class Trace:
    """Callback must durably/typed retain as its outer profile promises.

    No deadline is checked between an actual return and this callback.  If
    retention raises, the caller must stop and report that failure, not retry.
    """
    def __init__(self, retain):
        if not callable(retain):
            raise TypeError("Explicit complete-return retainer")
        self.retain = retain
        self.serial = 0
        self.counts = {}

    def call(self, operation, function, *args, **kwargs):
        self.serial += 1
        key = self.serial
        row = self.counts.setdefault(operation, {"requested": 0, "attempted": 0,
                    "returned": 0, "failed": 0, "retained_returns": 0})
        row["requested"] += 1
        self.retain({"id": key, "operation": operation, "phase": "request",
                     "args": args, "kwargs": kwargs})
        row["attempted"] += 1
        try:
            result = function(*args, **kwargs)
        except BaseException as error:
            row["failed"] += 1
            self.retain({"id": key, "operation": operation, "phase": "exception",
                         "type": type(error).__name__, "message": str(error)})
            raise
        row["returned"] += 1
        self.retain({"id": key, "operation": operation, "phase": "returned", "value": result})
        row["retained_returns"] += 1
        return result
