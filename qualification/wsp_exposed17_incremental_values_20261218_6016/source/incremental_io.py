"""Bounded byte decoding for the frozen, already exposed graph artifacts."""
import ast
from fractions import Fraction
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import struct
import tarfile
import zipfile


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode()


def load_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "duplicate JSON key")
            out[key] = value
        return out

    def reject(value):
        raise ValueError("nonfinite JSON constant: " + value)

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def relative(root, name):
    q = PurePosixPath(name)
    need(isinstance(name, str) and not q.is_absolute() and
         q.parts and all(p not in ("", ".", "..") for p in q.parts),
         "contained relative path")
    p = root / name
    p.resolve().relative_to(root.resolve())
    for ancestor in (p, *p.parents):
        if ancestor == root.parent:
            break
        need(not ancestor.is_symlink(), "no symlink input component")
    return p


def read_fixed(path, cap, pin=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap,
             "bounded regular input")
        pieces = []
        remaining = before.st_size
        while remaining:
            part = os.read(fd, min(remaining, 65536))
            need(bool(part), "complete stable input")
            pieces.append(part)
            remaining -= len(part)
        need(os.read(fd, 1) == b"", "no input growth")
        after = os.fstat(fd)
        key = lambda s: (s.st_dev, s.st_ino, s.st_size,
                         s.st_mtime_ns, s.st_ctime_ns)
        need(key(before) == key(after), "input did not change during read")
        raw = b"".join(pieces)
        if pin is not None:
            need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"],
                 "exact input byte identity: " + str(path))
        return raw
    finally:
        os.close(fd)


def write_once(path, value):
    raw = canonical(value)
    need(len(raw) <= 16 * 1024**2, "bounded result")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                 os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        offset = 0
        while offset < len(raw):
            wrote = os.write(fd, raw[offset:])
            need(wrote > 0, "complete output write")
            offset += wrote
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"path": path.name, "bytes": len(raw), "sha256": sha(raw)}


def gunzip(raw, cap=16 * 1024**2):
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
        out = stream.read(cap + 1)
    need(len(out) <= cap, "bounded gzip content")
    return out


def world_members(raw, counts):
    names = {
        "EXACT_VALUE_INDICES.private.npz",
        "EXACT_VALUE_TABLE.private.json.gz",
        "FULL_FORWARD.private.npz",
        "INPUTS.private.json.gz",
        "WORLD_CONTENT_MANIFEST.json",
        "WORLD_RESULT.private.json",
    }
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        entries = archive.getmembers()
        need(len(entries) == len(names) and
             {x.name for x in entries} == names, "exact original tar members")
        need(all(x.isfile() and not x.islnk() and not x.issym() and
                 0 <= x.size <= 16 * 1024**2 for x in entries),
             "regular bounded tar members")
        need(sum(x.size for x in entries) <= 32 * 1024**2,
             "bounded world expanded extent")
        out = {}
        for entry in entries:
            stream = archive.extractfile(entry)
            need(stream is not None, "tar member stream")
            with stream:
                payload = stream.read(entry.size + 1)
            need(len(payload) == entry.size, "complete tar member")
            out[entry.name] = payload
    manifest = load_json(out["WORLD_CONTENT_MANIFEST.json"])
    need(set(manifest) == {"files"} and len(manifest["files"]) == 5,
         "original five-file member manifest")
    seen = set()
    for pin in manifest["files"]:
        name = pin["path"]
        need(name in names - {"WORLD_CONTENT_MANIFEST.json"} and name not in seen,
             "member manifest domain")
        seen.add(name)
        need(len(out[name]) == pin["bytes"] and sha(out[name]) == pin["sha256"],
             "original member identity")
        counts["archive_member_hash_checks"] += 1
    return out


def npy_uint(npz_raw, name, descriptor, shape):
    with zipfile.ZipFile(io.BytesIO(npz_raw)) as archive:
        entries = archive.infolist()
        need(0 < len(entries) <= 32 and
             len({x.filename for x in entries}) == len(entries),
             "bounded unique NPZ members")
        need(all(not x.is_dir() and x.file_size <= 16 * 1024**2
                 for x in entries) and
             sum(x.file_size for x in entries) <= 32 * 1024**2,
             "bounded NPZ expanded extent")
        need(name in {x.filename for x in entries}, "selected NPY member")
        raw = archive.read(name)
    need(raw[:6] == b"\x93NUMPY" and raw[6:8] in (b"\x01\x00", b"\x02\x00"),
         "supported original NPY header")
    start = 10 if raw[6] == 1 else 12
    length = int.from_bytes(raw[8:start], "little")
    need(0 < length <= 4096 and start + length <= len(raw), "bounded NPY header")
    header = ast.literal_eval(raw[start:start + length].decode("latin1"))
    need(type(header) is dict and set(header) == {"descr", "fortran_order", "shape"}
         and header["descr"] == descriptor and header["fortran_order"] is False
         and header["shape"] == tuple(shape), "exact original NPY dtype/shape")
    count = 1
    for dimension in shape:
        need(type(dimension) is int and 0 < dimension <= 25000, "NPY dimension")
        count *= dimension
    width = {"|u1": 1, "|b1": 1, "<u4": 4}[descriptor]
    payload = raw[start + length:]
    need(len(payload) == count * width, "exact NPY payload extent")
    if width == 4:
        return tuple(x[0] for x in struct.iter_unpack("<I", payload))
    if descriptor == "|b1":
        need(all(x in (0, 1) for x in payload), "boolean payload")
    return tuple(payload)


def exact_pair(numerator, denominator, radix, bit_cap):
    need(type(numerator) is str and type(denominator) is str and
         len(numerator) <= 10000 and len(denominator) <= 10000,
         "bounded exact integer encoding")
    n, d = int(numerator, radix), int(denominator, radix)
    render = hex if radix == 16 else str
    need(render(n) == numerator and render(d) == denominator and d > 0,
         "canonical exact integer encoding")
    need(max(n.bit_length(), d.bit_length()) <= bit_cap, "exact input bit cap")
    value = Fraction(n, d)
    need(value.numerator == n and value.denominator == d,
         "reduced original fraction")
    return value


def value_vector_digest(values):
    return sha(canonical([[str(v.numerator), str(v.denominator)] for v in values]))


def fraction_object(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
