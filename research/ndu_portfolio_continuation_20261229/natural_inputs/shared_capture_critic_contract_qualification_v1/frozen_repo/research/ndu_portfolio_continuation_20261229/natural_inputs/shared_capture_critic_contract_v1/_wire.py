"""Strict small wire values; this module performs no I/O or execution."""
from dataclasses import asdict
from fractions import Fraction
import hashlib
import json
import math
import re
import struct

AUTHORITY = "DENY_ALL"
MAX_INTEGER = (1 << 63) - 1


def digest(value, label):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError(label)
    return value


def name(value, label):
    if type(value) is not str or re.fullmatch(r"[A-Za-z0-9_.:-]{1,96}", value) is None:
        raise ValueError(label)
    return value


def integer(value, label, maximum=MAX_INTEGER):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(label)
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False, ensure_ascii=True).encode("ascii")


def identity(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def object_identity(value):
    return identity(asdict(value))


def f64(word, label):
    if type(word) is not str or re.fullmatch(r"[0-9a-f]{16}", word) is None:
        raise ValueError(label)
    value = struct.unpack(">d", bytes.fromhex(word))[0]
    if not math.isfinite(value):
        raise ValueError(label)
    return value


def exact(word, label):
    return Fraction.from_float(f64(word, label))


def float_word(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("finite Python float")
    return struct.pack(">d", value).hex()


def strict_json(raw, maximum):
    if type(raw) is not bytes or not 0 < len(raw) <= maximum:
        raise ValueError("bounded JSON bytes")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON field")
            result[key] = value
        return result
    def constant(_):
        raise ValueError("non-finite JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
