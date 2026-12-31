"""Independent standard-library decoding and arithmetic; no candidate imports."""
from pathlib import Path
from fractions import Fraction as F
import ast
import hashlib
import io
import json
import math
import sqlite3
import struct
import zipfile

CHECKS = 0
TINY = F(1, 2**1074)


def need(value, label):
    global CHECKS
    CHECKS += 1
    if not value:
        raise AssertionError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return dict(bytes=len(raw), sha256=sha(raw))


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def read(path):
    return json.loads(Path(path).read_bytes())


def arrays(raw, count):
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(len(z.namelist()) == len(set(z.namelist())) == count, "unique NPZ members")
        for item in z.infolist():
            need(not item.is_dir() and "/" not in item.filename and item.filename.endswith(".npy")
                 and item.file_size <= 1024**2 and not item.flag_bits & 1, "bounded flat member")
            data = z.read(item)
            need(data[:8] == b"\x93NUMPY\x01\x00", "NPY v1")
            n = struct.unpack("<H", data[8:10])[0]
            need(n <= 4096, "bounded header")
            h = ast.literal_eval(data[10:10+n].decode())
            need(set(h) == {"descr", "shape", "fortran_order"} and h["fortran_order"] is False
                 and h["descr"] in ("|u1", "<f4", "<f8") and type(h["shape"]) is tuple
                 and all(type(k) is int and k >= 0 for k in h["shape"]), "array header contract")
            body = data[10+n:]
            need(len(body) == math.prod(h["shape"])*{"|u1": 1, "<f4": 4, "<f8": 8}[h["descr"]], "array body")
            result[item.filename[:-4]] = (h["descr"], h["shape"], body)
    return json.loads(result.pop("metadata")[2]), result


def array_digest(meta, values):
    h = hashlib.sha256(json.dumps(meta, sort_keys=True, allow_nan=False).encode())
    for name in sorted(values):
        dtype, shape, body = values[name]
        h.update(name.encode()+str((shape, dtype)).encode()+body)
    return h.hexdigest()


def numbers(raw, n, kind="d"):
    need(len(raw) == n*struct.calcsize("<"+kind), "complete vector")
    values = struct.unpack("<"+str(n)+kind, raw)
    need(all(math.isfinite(v) for v in values), "finite vector")
    return values


def state(raw, core):
    m, a = arrays(raw, 4)
    need(set(m) == {"core_id", "cursor", "physical_time", "receipt", "receipt_cursor"}
         and m["core_id"] == core and type(m["cursor"]) is int and 0 <= m["cursor"] < 2**63
         and math.isfinite(m["physical_time"]) and m["physical_time"] >= 0, "state metadata")
    need(set(a) == {"boundary", "ready", "memory"}, "state arrays")
    for name, shape in (("boundary", (2, 64)), ("ready", (2, 64)), ("memory", (4, 15))):
        need(a[name][:2] == ("<f8", shape), "state layout")
        need(all(-1e-12 <= x <= 1+1e-12 for x in numbers(a[name][2], math.prod(shape))), "state bounds")
    r, c = m["receipt"], m["receipt_cursor"]
    need(type(r) is int and r in (-1, 0, 1) and type(c) is int
         and ((r == 0 and c == -1) or (r != 0 and 0 <= c < m["cursor"])), "receipt frontier")
    return m, a


def dot(weights, values, observed):
    n = len(values)
    need(len(weights) == n, "dot dimensions")
    terms = [F.from_float(a)*F.from_float(b) for a, b in zip(weights, values)]
    bound = F(2*n+1, 2**53-2*n-1)*sum(map(abs, terms), F())+(4*n+4)*TINY
    need(abs(F.from_float(observed)-sum(terms, F())) <= bound, "F64 dot envelope")


TABLES = ("models", "cells", "lineage", "sessions", "events",
          "native_events_v1", "active_cell_leases_v1")
ORDER = dict(models="id", cells="id", lineage="cell,epoch", sessions="id",
             events="session,seq", native_events_v1="session,seq",
             active_cell_leases_v1="session")


def array_record(item, shape, dtype="<f8"):
    need(set(item) == {"dtype", "shape", "raw_hex", "bytes", "sha256"},
         "closed traced array record")
    need(item["dtype"] == dtype and item["shape"] == list(shape),
         "trace dtype and shape")
    raw = bytes.fromhex(item["raw_hex"])
    need(pin(raw) == {k: item[k] for k in ("bytes", "sha256")},
         "complete traced array bytes")
    return numbers(raw, math.prod(shape), "d" if dtype == "<f8" else "f")


def state_record(item, core):
    need(set(item) == {"state_npz_hex", "bytes", "sha256"},
         "closed traced State record")
    raw = bytes.fromhex(item["state_npz_hex"])
    need(pin(raw) == {k: item[k] for k in ("bytes", "sha256")}, "traced State pin")
    return raw, *state(raw, core)


def finite_dot(weights, values, observed):
    n = len(values)
    need(len(weights) == n, "independent finite dot dimension")
    terms = [F.from_float(a)*F.from_float(b) for a, b in zip(weights, values)]
    exact = sum(terms, F())
    bound = F(2*n+1, 2**53-2*n-1)*sum(map(abs, terms), F())+(4*n+4)*TINY
    need(abs(F.from_float(observed)-exact) <= bound, "independent finite dot bound")
    return exact, bound


def database(path):
    need(path.is_file() and not path.is_symlink(), "ordinary original DB")
    need(all(not path.with_name(path.name+s).exists() for s in ("-wal", "-shm")),
         "closed DB has no unmerged sidecar")
    db = sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)
    try:
        need(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
             "read-only SQLite structural integrity")
        need(db.execute("PRAGMA foreign_key_check").fetchall() == [], "no orphan rows")
        names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        need(names in (set(TABLES[:5]), set(TABLES)), "closed database tables")
        rows = {t: db.execute("SELECT * FROM "+t+" ORDER BY "+ORDER[t]).fetchall()
                for t in TABLES if t in names}
        schemas = [list(r) for r in db.execute(
            "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name")]
        if "native_events_v1" in names:
            need(db.execute("PRAGMA table_info(native_events_v1)").fetchall() == [
                (0, "session", "TEXT", 1, None, 1), (1, "seq", "INTEGER", 1, None, 2),
                (2, "payload", "BLOB", 1, None, 0), (3, "payload_sha", "TEXT", 1, None, 0)],
                "native exact columns")
            need(db.execute("PRAGMA foreign_key_list(native_events_v1)").fetchall() == [
                (0, 0, "events", "session", "session", "NO ACTION", "NO ACTION", "NONE"),
                (0, 1, "events", "seq", "seq", "NO ACTION", "NO ACTION", "NONE")],
                "native original composite foreign key")
            need(db.execute("PRAGMA table_info(active_cell_leases_v1)").fetchall() == [
                (0, "session", "TEXT", 1, None, 1), (1, "payload", "BLOB", 1, None, 0),
                (2, "payload_sha", "TEXT", 1, None, 0)], "active lease exact columns")
            need(db.execute("PRAGMA foreign_key_list(active_cell_leases_v1)").fetchall() == [
                (0, 0, "sessions", "session", "id", "NO ACTION", "NO ACTION", "NONE")],
                "active lease exact foreign key")
        return dict(rows=rows, schemas=schemas)
    finally:
        db.close()


def snapshot(data):
    converted = {}
    for table, rows in data["rows"].items():
        values = [[dict(blob=pin(v)) if type(v) is bytes else v for v in row]
                  for row in rows]
        converted[table] = sorted(values, key=canon)
    return dict(schemas=data["schemas"], tables=converted)
