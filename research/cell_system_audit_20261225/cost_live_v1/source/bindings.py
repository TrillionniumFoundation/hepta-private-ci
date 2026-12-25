"""Immutable-file primitives; no dataset/model access at import time."""
import hashlib
import json
import os
import pathlib
import re
import stat
import struct

Q = 1 << 24
ARMS = ("frozen", "hia_local", "reverse_mode", "box_lsq", "two_sided", "last_row", "shuffled_credit")
SEEDS = tuple(range(20261223101, 20261223109))
HEAD = "555b6055d7ff17abf1e503821dd95f9839213511"
PROTOCOL = "8859070a3894b0fd78a80fe44a82280f35550120a46fbc2cad06a2c2eeea868b"
MAX_ACTIVE_NS = 1_200_000_000_000
HEX = re.compile(r"[0-9a-f]{64}\Z")
TOKEN = re.compile(r"[A-Za-z0-9_.:/-]{1,128}\Z")

class UnclosedInterface(RuntimeError):
    """A required real producer/receipt is absent; never substitute a success flag."""

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(value, name="digest"):
    require(type(value) is str and HEX.fullmatch(value) is not None, name)
    return value

def integer(value, low, high, name):
    require(type(value) is int and low <= value <= high, name)
    return value

def token(value, name="token"):
    require(type(value) is str and TOKEN.fullmatch(value) is not None, name)
    return value

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result

def decode(raw):
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode()

def checked_path(path):
    path = pathlib.Path(path)
    require(path.is_absolute() and ".." not in path.parts, "absolute normalized artifact path")
    for parent in (path, *path.parents):
        require(not parent.is_symlink(), "artifact has no symlink component")
    return path

def read(path, cap=128 * 1024 * 1024):
    path = checked_path(path)
    with path.open("rb") as handle:
        before = os.fstat(handle.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= cap, "bounded independent regular artifact")
        raw = handle.read(cap + 1)
        after = os.fstat(handle.fileno())
    require(len(raw) == before.st_size
            and (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "artifact changed during read")
    return raw

def pin(path, cap=128 * 1024 * 1024):
    raw = read(path, cap)
    return {"path": str(pathlib.Path(path)), "bytes": len(raw), "sha256": sha(raw)}

def pinned(record, cap=128 * 1024 * 1024):
    require(type(record) is dict and set(record) == {"path", "bytes", "sha256"}, "FilePin schema")
    integer(record["bytes"], 0, cap, "pinned artifact bound")
    digest(record["sha256"])
    raw = read(record["path"], cap)
    require(len(raw) == record["bytes"] and sha(raw) == record["sha256"], "actual pinned artifact bytes")
    return raw

def put(path, raw, cap=128 * 1024 * 1024):
    path = checked_path(path)
    require(type(raw) is bytes and len(raw) <= cap, "bounded output bytes")
    require(path.parent.is_dir(), "pre-existing exact output directory")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(path, cap)

def put_json(path, value, cap=128 * 1024 * 1024):
    return put(path, json_bytes(value), cap)

def numeric_sha(values):
    require(type(values) is list and len(values) <= 192, "bounded numeric vector")
    for value in values:
        integer(value, -(1 << 63), (1 << 63) - 1, "signed i64")
    return sha(struct.pack("<" + str(len(values)) + "q", *values))

def unit(arm, seed):
    require(type(arm) is str and arm in ARMS, "fixed seven arms")
    integer(seed, SEEDS[0], SEEDS[-1], "fixed eight seeds")
    return arm + ":" + str(seed)
