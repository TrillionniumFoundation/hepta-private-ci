"""Bounded exact artifacts for the frozen two-law, fixed-hinge experiment."""
from fractions import Fraction as F
from hashlib import sha256
import importlib.util
import json
import math
import os
from pathlib import Path
import struct
import zipfile

ZERO, ONE = F(0), F(1)
EXACT = {}
COUNTS = {}
MAX_BITS = 65536
MAX_FILE = 32 * 1024**2
MAX_TOTAL = 128 * 1024**2


def need(ok, why):
    if not ok:
        raise ValueError(why)


def count(name, amount=1):
    COUNTS[name] = COUNTS.get(name, 0) + amount


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def checked(q):
    need(type(q) is F and max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= MAX_BITS, "rational extent")
    return q


def fraction_bytes(q):
    checked(q)
    n, d = abs(q.numerator), q.denominator
    a = n.to_bytes(max(1, (n.bit_length() + 7) // 8), "big")
    b = d.to_bytes(max(1, (d.bit_length() + 7) // 8), "big")
    return struct.pack(">BII", int(q < 0), len(a), len(b)) + a + b


def rec(q):
    key = sha256(fraction_bytes(q)).hexdigest()
    EXACT[key] = {"negative": q < 0, "numerator_hex": format(abs(q.numerator), "x"), "denominator_hex": format(q.denominator, "x")}
    n, d = q.numerator * (1 << 64), q.denominator
    return {"sha256": key, "Q64": [n // d, -((-n) // d)], "display": float(q)}


def decoded_record(reference, dictionary):
    row = dictionary[reference["sha256"]]
    n, d = int(row["numerator_hex"], 16), int(row["denominator_hex"], 16)
    need(d > 0 and math.gcd(n, d) == 1 and not (n == 0 and row["negative"]), "canonical saved rational")
    q = checked(F(-n if row["negative"] else n, d))
    need(sha256(fraction_bytes(q)).hexdigest() == reference["sha256"], "saved rational identity")
    return q


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def write(path, value, binary=False):
    path = Path(path)
    raw = value if binary else encoded(value)
    need(len(raw) <= MAX_FILE, "file extent")
    need(sum(p.stat().st_size for p in path.parent.iterdir() if p.is_file()) + len(raw) <= MAX_TOTAL, "output total extent")
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return {"file": path.name, **pin(raw)}


def pinned(path, expected):
    raw = Path(path).read_bytes()
    need(pin(raw) == expected, "input differs: " + Path(path).name)
    return raw


def load_legacy(path, expected):
    pinned(path, expected)
    spec = importlib.util.spec_from_file_location("hepta_joint_eta1_legacy_probability", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_saved_zip(path, expected, expected_members):
    pinned(path, expected)
    with zipfile.ZipFile(path) as z:
        need(len(z.namelist()) == len(set(z.namelist())) and set(z.namelist()) == set(expected_members) | {"ORIGINAL_FILE_MANIFEST.json"}, "saved result ZIP members")
        manifest = json.loads(z.read("ORIGINAL_FILE_MANIFEST.json"))
        need(manifest == expected_members, "saved result ZIP manifest")
        values = {}
        for name, expected in expected_members.items():
            raw = z.read(name)
            need(pin(raw) == expected, "saved result member differs")
            values[name] = json.loads(raw)
    return values


def add(target, source, scale=ONE):
    for col, value in source.items():
        total = checked(target.get(col, ZERO) + value * scale)
        if total:
            target[col] = total
        else:
            target.pop(col, None)
    return target


def scaled(row, factor):
    return add({}, row, factor)


def dot(row, values):
    return checked(sum((coefficient * values[col] for col, coefficient in row.items()), ZERO))
