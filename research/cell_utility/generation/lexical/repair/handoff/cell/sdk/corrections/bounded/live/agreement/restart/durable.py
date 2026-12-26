"""Explicit finite state across two independent SQLite stores. Never store original tools."""
from collections import Counter
import json
from pathlib import Path
import sqlite3
from time import time_ns
import zlib

from ...stream import require
from ..wire import Worker

VERSION = "wire4/method1/symbol7/kt1/preflush8"
SIDES = ("sender", "reader")
WIDTH = 8


class Refused(ValueError):
    pass


def open_db(root, side):
    require(side in SIDES, "side")
    path = Path(root)/(side+".sqlite")
    if not path.is_file():
        raise Refused("missing endpoint")
    db = sqlite3.connect(path)
    db.execute("PRAGMA synchronous=FULL")
    return db


def initialize(root, version=VERSION):
    path = Path(root)
    require(path.is_dir() and not any(path.iterdir()), "new stream only")
    scope = time_ns()
    for side in SIDES:
        db = sqlite3.connect(path/(side+".sqlite"))
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("CREATE TABLE meta (side TEXT, scope INTEGER, version TEXT, disabled INTEGER)")
        db.execute("INSERT INTO meta VALUES (?,?,?,0)", (side, scope, version))
        if side == "sender":
            db.execute("CREATE TABLE intents (i INTEGER PRIMARY KEY, op BLOB, output BLOB)")
            db.execute("CREATE TABLE accepted (seq INTEGER PRIMARY KEY, request BLOB, reply BLOB)")
        else:
            db.execute("CREATE TABLE latest (id INTEGER PRIMARY KEY, seq INTEGER, request BLOB, "
                       "reply BLOB, snapshot BLOB, completed INTEGER)")
            db.execute("CREATE TABLE consumed (seq INTEGER PRIMARY KEY, first INTEGER, last INTEGER)")
            db.execute("INSERT INTO latest VALUES (1,0,?,?,?,0)", (b"", b"", dump(Worker(WIDTH))))
        db.commit()
        db.close()


def dump(worker):
    state = worker.kt
    body = dict(all=state.all, counts=sorted(state.counts.items()), last=sorted(state.last.items()),
                history=sorted((m, h, v) for (m, h), v in state.values.items()),
                stats=dict(worker.stats), window=worker.open)
    return zlib.compress(json.dumps(body, sort_keys=True, separators=(",", ":")).encode(), 1)


def restore(blob):
    body = json.loads(zlib.decompress(blob))
    worker = Worker(WIDTH)
    state = worker.kt
    state.all = body["all"]
    state.counts.update(body["counts"])
    state.last.update(body["last"])
    state.values.update({(m, h): v for m, h, v in body["history"]})
    worker.stats = Counter(body["stats"])
    worker.open = [(tuple(m), tuple(p)) for m, p in body["window"]]
    require(dump(worker) == blob, "storage schema")
    return worker


def revoke(root, partial=False):
    for side in SIDES:
        db = open_db(root, side)
        tables = ("intents", "accepted") if side == "sender" else ("consumed", "latest")
        with db:
            db.execute("UPDATE meta SET disabled=1")
            for table in tables:
                db.execute("DELETE FROM "+table)
        db.close()
        if partial:
            break


def inspect(root):
    rows = []
    for side in SIDES:
        db = open_db(root, side)
        rows.append(db.execute("SELECT side,scope,version,disabled FROM meta").fetchone())
        db.close()
    return rows


def check(root, version=VERSION):
    data = inspect(root)
    if tuple(x[0] for x in data) != SIDES or data[0][1] != data[1][1]:
        raise Refused("stores do not match")
    if any(row[3] for row in data):
        if not all(row[3] for row in data):
            revoke(root)
        raise Refused("stream withdrawn")
    if version != VERSION or any(row[2] != VERSION for row in data):
        raise Refused("incompatible wire, features or model")


def space(root):
    out = {}
    sizes = dict(sender=("SELECT sum(length(op)+coalesce(length(output),0)) FROM intents",
                         "SELECT sum(length(request)+length(reply)) FROM accepted"),
                 reader=("SELECT sum(length(request)+length(reply)+length(snapshot)) FROM latest",))
    for side in SIDES:
        db = open_db(root, side)
        out[side+"_blobs"] = sum(db.execute(q).fetchone()[0] or 0 for q in sizes[side])
        db.close()
        out[side+"_bytes"] = (Path(root)/(side+".sqlite")).stat().st_size
    out["retained"] = sum(p.stat().st_size for p in Path(root).iterdir())
    return out
