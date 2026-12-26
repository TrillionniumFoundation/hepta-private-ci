"""Persistent snapshots with disjoint, stopped-writer withdrawal and strict version boundaries."""
from collections import Counter
import json
from pathlib import Path
import sqlite3
import zlib

from ....stream import require
from ...client import Agree
from ...wire import Worker
from ..durable import SIDES, VERSION as OLD, WIDTH, Refused, initialize, inspect, open_db, dump, restore
from ..engine import apply, Journal

VERSION = OLD+"/bounded-reader/snapshot1"
INTERVALS = (1, 4, 16, 64, 0)


def create(root, interval):
    require(interval in INTERVALS, "interval")
    initialize(root, VERSION)
    db = open_db(root, "sender")
    with db:
        db.execute("CREATE TABLE checkpoint (id INTEGER PRIMARY KEY, k INTEGER, i INTEGER, "
                   "seq INTEGER, trial INTEGER, version TEXT, body BLOB)")
        db.execute("INSERT INTO checkpoint VALUES (1,?,0,0,0,?,?)", (interval, VERSION, b""))
    db.close()


def stop(root, partial=False):
    for side in SIDES:
        db = open_db(root, side)
        with db:
            db.execute("UPDATE meta SET disabled=1")
            tables = ("intents", "accepted", "checkpoint") if side == "sender" else ("latest", "consumed")
            for name in tables:
                db.execute("DELETE FROM "+name)
        db.close()
        if partial:
            break


def model_copy(model):
    proxy = Worker(WIDTH)
    proxy.kt = model
    return json.loads(zlib.decompress(dump(proxy)))


def restore_model(data):
    return restore(zlib.compress(json.dumps(data, separators=(",", ":"), sort_keys=True).encode(), 1)).kt


def encode(client, i, interval):
    require(not (client.ready or client.closed or client.pending or client.flight or client.batches
                 or client.labels or client.masses), "unconfirmed boundary")
    require(client.confirmed == client.control["events"] and client.total["trials"] % interval == 0,
            "not a confirmed checkpoint")
    body = dict(version=VERSION, interval=interval, i=i, seq=client.link.seq, model=model_copy(client.kt),
                shadow=model_copy(client.shadow), total=client.total, control=client.control,
                waits=sorted(client.waits.items()), confirmed=client.confirmed,
                cost=client.link.cost, op="E", reply="K")
    return zlib.compress(json.dumps(body, separators=(",", ":"), sort_keys=True).encode(), 1)


def record(db, interval):
    rows = db.execute("SELECT k,i,seq,trial,version,body FROM checkpoint").fetchall()
    if len(rows) != 1:
        raise Refused("missing checkpoint")
    k, i, seq, trial, version, blob = rows[0]
    if interval != k or k not in INTERVALS or version != VERSION:
        raise Refused("different checkpoint cadence or version")
    if not blob:
        if (i, seq, trial) != (0, 0, 0):
            raise Refused("missing checkpoint body")
        return i, seq, trial, None
    data = json.loads(zlib.decompress(blob))
    if (not k or trial % k or not trial or data["version"] != VERSION or data["interval"] != k
            or (i, seq, trial) != (data["i"], data["seq"], data["total"]["trials"])
            or data["op"] != "E" or data["reply"] != "K"
            or data["confirmed"] != data["control"].get("events", 0)):
        raise Refused("inconsistent checkpoint")
    return i, seq, trial, data


def tail(db, table, key, base):
    low, high, n = db.execute(f"SELECT min({key}),max({key}),count(*) FROM {table}").fetchone()
    if n and (low != base+1 or high != base+n):
        raise Refused("tail not consecutive")
    return base+n


def verify(root, interval, version=VERSION):
    inventory = inspect(root)
    if tuple(x[0] for x in inventory) != SIDES or inventory[0][1] != inventory[1][1]:
        raise Refused("unmatched stores")
    if any(r[3] for r in inventory):
        if not all(r[3] for r in inventory):
            stop(root)
        raise Refused("withdrawn")
    if version != VERSION or any(r[2] != version for r in inventory):
        raise Refused("old record")
    sender, peer = (open_db(root, name) for name in SIDES)
    try:
        i, seq, _, base = record(sender, interval)
        known = tail(sender, "intents", "i", i)
        ack = tail(sender, "accepted", "seq", seq)
        pending = sender.execute("SELECT i FROM intents WHERE output IS NULL").fetchall()
        if pending and pending != [(known,)]:
            raise Refused("incomplete intent prefix")
        latest = peer.execute("SELECT seq,snapshot FROM latest WHERE id=1").fetchone()
        if latest is None or latest[0] < ack or latest[0] > ack+int(bool(pending)):
            raise Refused("receiver does not match confirmed progress")
        if base:
            worker = restore(latest[1])
            if worker.stats["events"] < base["confirmed"]:
                raise Refused("receiver lost acknowledged events")
    finally:
        sender.close()
        peer.close()


def hydrate(db, interval, out=None, src=None, kind=Journal):
    i, seq, trial, data = record(db, interval)
    link = kind(db, out, src)
    link.seq = seq
    client = Agree(link)
    if data:
        client.kt = restore_model(data["model"])
        client.shadow = restore_model(data["shadow"])
        client.total, client.control = Counter(data["total"]), Counter(data["control"])
        client.waits = Counter(dict(data["waits"]))
        client.confirmed = data["confirmed"]
        link.cost = Counter(data["cost"])
    pending, known = None, i
    for j, op, output in db.execute("SELECT i,op,output FROM intents ORDER BY i"):
        require(j == known+1 and pending is None, "inconsistent intent")
        if output is None:
            pending = op
        else:
            require(apply(client, op) == output, "mismatched input replay")
            known = j
    link.local_only = False
    return client, known, pending, (i, seq, trial)


def probe(root, interval, index):
    path = (Path(root)/"sender.sqlite").resolve().as_uri()+"?mode=ro"
    db = sqlite3.connect(path, uri=True)
    try:
        client, known, pending, (i, seq, trial) = hydrate(db, interval)
        require(known == index and not pending and not client.ready and not client.flight, "not at boundary")
        suffix = client.total["trials"]-trial
        require(not interval or 0 <= suffix < interval, "tail limit")
        return suffix, known-i, client.link.seq-seq, client.confirmed
    finally:
        db.close()
