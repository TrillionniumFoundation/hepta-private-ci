"""Account for endpoint provisioning outside the service write interval."""
from collections import Counter
from pathlib import Path
import sqlite3
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

from .....stream import require
from ...durable import SIDES, Refused, inspect, open_db
from ..snapshot import stop as downstream_stop
from ..delta import transport
from ..pages.layout import inspect as layout, survey
from ..writes.instrumentation import process

MODES = ("ram", "input", "output")
SIZE = 512
VERSION = {k: "upstream-v1/"+k for k in MODES}
CONNECT = sqlite3.connect


def bootstrap(root, mode):
    report = {which: Counter() for which in ("host", *SIDES)}

    class Initial(sqlite3.Connection):
        def __init__(self, path, **kwargs):
            self.side = Path(path).stem
            self.tick, self.cpu = perf_counter_ns(), process_time_ns()
            self.before = process()
            empty = not Path(path).exists()
            super().__init__(path, **kwargs)
            if empty:
                self.execute(f"PRAGMA page_size={SIZE}")

        def close(self):
            super().close()
            counters = report[self.side]
            counters.update({k: v-self.before[k] for k, v in process().items()})
            counters.update(ns=perf_counter_ns()-self.tick, cpu=process_time_ns()-self.cpu)

    def provision(path):
        return CONNECT(path, factory=Initial)

    with patch.object(sqlite3, "connect", provision):
        transport.create(root, "delta")
    if mode != "ram":
        scope = inspect(root)[0][1]
        db = provision(Path(root)/"host.sqlite")
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("CREATE TABLE meta (scope INTEGER, version TEXT, disabled INTEGER)")
        db.execute("CREATE TABLE last (id INTEGER PRIMARY KEY, i INTEGER, op BLOB, result BLOB)")
        with db:
            db.execute("INSERT INTO meta VALUES (?,?,0)", (scope, VERSION[mode]))
        db.close()
        db = host_db(root)
        layout(db, SIZE)
        db.close()
    survey(SIZE, root)
    return report


def host_db(root):
    path = Path(root)/"host.sqlite"
    if not path.is_file():
        raise Refused("host not available")
    db = CONNECT(path)
    db.execute("PRAGMA synchronous=FULL")
    return db


def stop(root, mode, through=3):
    require(mode != "ram" and through in (1, 2, 3), "durable host required")
    db = host_db(root)
    with db:
        db.execute("UPDATE meta SET disabled=1")
        db.execute("DELETE FROM last")
    db.close()
    if through >= 2:
        downstream_stop(root, partial=through == 2)


def verify(root, mode):
    if mode == "ram":
        if (Path(root)/"host.sqlite").exists():
            raise Refused("durable store cannot be opened as RAM")
        return
    db = host_db(root)
    scope, version, disabled = db.execute("SELECT scope,version,disabled FROM meta").fetchone()
    row = db.execute("SELECT i,result IS NOT NULL FROM last WHERE id=1").fetchone()
    db.close()
    peers = inspect(root)
    if any(side[1] != scope for side in peers):
        raise Refused("different endpoint scope")
    if disabled or any(side[3] for side in peers):
        stop(root, mode)
        raise Refused("withdrawn")
    if version != VERSION[mode]:
        raise Refused("incompatible upstream")
    db = open_db(root, "sender")
    try:
        tail = db.execute("SELECT i,output IS NOT NULL FROM intents ORDER BY i DESC LIMIT 1").fetchone()
        base = db.execute("SELECT i FROM checkpoint").fetchone()
    finally:
        db.close()
    if not base:
        raise Refused("no sender checkpoint")
    last, complete = tail or (base[0], True)
    host, stored = row or (0, False)
    if (host not in (last, last+1) or (host != last and not complete)
            or (stored and (mode != "output" or not complete or host != last))):
        raise Refused("different sender and host progress")


def space(root, mode):
    sizes = {side: (Path(root)/(side+".sqlite")).stat().st_size for side in SIDES}
    sizes["host"] = sizes["body"] = 0
    if mode != "ram":
        db = host_db(root)
        try:
            sizes["host"] = (Path(root)/"host.sqlite").stat().st_size
            sizes["body"] = db.execute("SELECT coalesce(sum(length(op)+coalesce(length(result),0)),0) FROM last").fetchone()[0]
        finally:
            db.close()
    return sizes
