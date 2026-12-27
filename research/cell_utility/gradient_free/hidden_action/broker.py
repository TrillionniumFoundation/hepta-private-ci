"""Same-store simulated execution. A ticket identifies a prior request, never authorizes it alone."""
import math
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import struct
import sys
from time import monotonic_ns

from ..hidden_durable import durable as d
from ..hidden_hot import wire
from ..hidden_snapshot import reader
from ..hidden_pressure.guard import key

SCHEMA = (
    "CREATE TABLE runtime(singleton INTEGER PRIMARY KEY CHECK(singleton=1),"
    "generation INTEGER NOT NULL,intent BLOB)",
    "INSERT INTO runtime VALUES(1,1,NULL)",
    "CREATE TABLE inputs(actor INTEGER,slot INTEGER,basis TEXT NOT NULL,body BLOB NOT NULL,"
    "PRIMARY KEY(actor,slot))",
    "CREATE TABLE offers(actor INTEGER,event TEXT,ticket TEXT NOT NULL UNIQUE,binding BLOB NOT NULL,"
    "generation INTEGER NOT NULL,version INTEGER NOT NULL,basis TEXT NOT NULL,seal TEXT NOT NULL,"
    "snapshot TEXT NOT NULL,choice INTEGER NOT NULL,deadline INTEGER NOT NULL,PRIMARY KEY(actor,event))",
    "CREATE TABLE effects(actor INTEGER,event TEXT,version INTEGER NOT NULL,choice INTEGER NOT NULL,"
    "decision INTEGER NOT NULL,PRIMARY KEY(actor,event))"
)
ACTIVE = """
    FROM offers a, runtime r, meta g
    WHERE g.id=1 AND r.singleton=1 AND r.intent IS NULL AND a.generation=r.generation
      AND a.actor=? AND a.event=? AND a.ticket=?
      AND json_type(g.value,'$.pending')='null'
      AND a.version=json_extract(g.value,'$.version')
      AND a.version=json_extract(g.value,'$.delivery.version')
      AND a.basis=json_extract(g.value,'$.basis')
      AND a.seal=json_extract(g.value,'$.digests.model')
      AND a.snapshot=json_extract(g.value,'$.delivery.hash')
"""
# Trusted tests alone can select the broken path. It discards all liveness checks.
UNCHECKED = " FROM offers a WHERE a.actor=? AND a.event=? AND a.ticket=?"
EFFECT = """
WITH instant(t) AS MATERIALIZED (SELECT trusted_clock())
INSERT INTO effects(actor,event,version,choice,decision)
SELECT a.actor,a.event,a.version,a.choice,(SELECT t FROM instant)
"""


def setup(root, basis, rows):
    with d.connect(root/"witness", "gate") as db, d.transaction(db):
        for sql in SCHEMA:
            db.execute(sql)
        db.executemany("INSERT INTO inputs VALUES(0,?,?,?)",
                       ((i, basis, data) for i, data in enumerate(rows)))


def begin_withdrawal(root, command):
    """Only a trusted, authenticated writer may enter. Every new writer uses this barrier."""
    ticket = command["request"]
    with d.connect(root/"witness", "gate") as db, d.transaction(db):
        state = d.admin(db)
        reader.check(command["operation"] == "submit" and command["actor"] == ticket["owner"]
                     and state["pending"] is None and state["version"] == ticket["version"]
                     and state["basis"] == ticket["basis"] and state["bits"] == ticket["bits"])
        reader.check(db.execute("UPDATE runtime SET intent=? WHERE singleton=1 AND intent IS NULL",
                                (key(command),)).rowcount == 1)


def finish_withdrawal(root, command):
    ticket = command["request"]
    version = ticket["version"]+1
    with d.connect(root/"witness", "gate") as db, d.transaction(db):
        state = d.admin(db)
        reader.inspect(root/"delivery", state, dict(operation="read", version=version, basis=ticket["basis"]))
        row = db.execute("SELECT digest,version FROM receipt WHERE event=?", (ticket["id"],)).fetchone()
        reader.check(row == (key(ticket).hex(), version))
        reader.check(db.execute("UPDATE runtime SET intent=NULL WHERE singleton=1 AND intent=?",
                                (key(command),)).rowcount == 1)


def pick(vector, model):
    reader.check(len(vector) > 0 and len(vector) % 8 == 0 and len(model) == len(vector)*10)
    values = struct.unpack("<"+"d"*(len(vector)//8), vector)
    cols = zip(*struct.iter_unpack("<10d", model))
    scores = [math.fsum(x*w for x, w in zip(values, weights, strict=True)) for weights in cols]
    reader.check(all(map(math.isfinite, scores)))
    return max(range(10), key=scores.__getitem__)


def stage(root, db, actor, doc):
    reader.check(set(doc) == {"operation", "event", "version", "slot", "ttl_ms"}
                 and type(doc["slot"]) is int and 0 <= doc["slot"] < 1_000_000
                 and type(doc["version"]) is int and 0 < doc["version"] < 2**62
                 and type(doc["ttl_ms"]) is int and 1 <= doc["ttl_ms"] <= 60000)
    with d.transaction(db):
        state = d.admin(db)
        generation, pending = db.execute("SELECT generation,intent FROM runtime WHERE singleton=1").fetchone()
        reader.check(pending is None and state["pending"] is None and state["version"] == doc["version"])
        prior = db.execute("SELECT ticket,binding FROM offers WHERE actor=? AND event=?",
                           (actor, doc["event"])).fetchone()
        if prior is not None:
            ticket, binding = prior
            reader.check(binding == key(doc) and eligible(db, (actor, doc["event"], ticket)))
        else:
            row = db.execute("SELECT body FROM inputs WHERE actor=? AND slot=? AND basis=?",
                             (actor, doc["slot"], state["basis"])).fetchone()
            reader.check(row is not None)
            _, model = reader.inspect(root/"delivery", state, dict(operation="read",
                                      version=doc["version"], basis=state["basis"]))
            choice = pick(row[0], model)
            ticket = secrets.token_hex(16)
            deadline = monotonic_ns()+doc["ttl_ms"]*1_000_000
            db.execute("INSERT INTO offers VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                       (actor, doc["event"], ticket, key(doc), generation, doc["version"], state["basis"],
                        state["digests"]["model"], state["delivery"]["hash"], choice, deadline))
    return dict(status="queued", ticket=ticket, version=doc["version"])


def eligible(db, identity):
    return db.execute("SELECT 1"+ACTIVE+" AND ? < a.deadline", (*identity, monotonic_ns())).fetchone() is not None


def receipt(db, identity):
    row = db.execute("SELECT e.version FROM offers a JOIN effects e USING(actor,event)"
                     " WHERE a.actor=? AND a.event=? AND a.ticket=?", identity).fetchone()
    return dict(status="recorded", version=row[0]) if row else None


def pause(signal):
    signal.sendall(b"H")
    reader.check(wire.read(signal, 1) == b"R")


def perform(db, actor, doc, legacy=False, point="", signal=None):
    reader.check(set(doc) == {"operation", "event", "ticket"} and isinstance(doc["ticket"], str)
                 and len(doc["ticket"]) == 32)
    identity = actor, doc["event"], doc["ticket"]
    if legacy or point == "inspected":
        # Release the preliminary inspection before any optional scheduling pause.
        with d.transaction(db):
            old = receipt(db, identity)
            if old:
                return old
            reader.check(eligible(db, identity))
        if point == "inspected":
            pause(signal)
    with d.transaction(db):
        old = receipt(db, identity)
        if old:
            return old
        # Sample a trusted monotonic time inside the write transaction. The deadline
        # applies to the decision, not the later WAL/journal sync or acknowledgement.
        db.create_function("trusted_clock", 0, monotonic_ns)
        rule = UNCHECKED if legacy else ACTIVE+" AND (SELECT t FROM instant) < a.deadline"
        db.execute(EFFECT+rule, identity)
        reader.check(db.execute("SELECT changes()").fetchone() == (1,))
        version, = db.execute("SELECT version FROM effects WHERE actor=? AND event=?", identity[:2]).fetchone()
        if point == "written":
            pause(signal)
        if point == "before_commit":
            os._exit(d.EXIT)
    if point == "after_commit":
        os._exit(d.EXIT)
    return dict(status="applied", version=version)


def handle(root, actor, doc, legacy=False, point="", signal=None):
    reader.check(type(doc) is dict and isinstance(doc.get("event"), str) and 0 < len(doc["event"]) <= 96
                 and type(actor) is int and 0 <= actor < 4)
    with d.connect(root/"witness", "gate") as db:
        if doc.get("operation") == "propose":
            result = stage(root, db, actor, doc)
            if point == "after_stage":
                os._exit(d.EXIT)
            return result
        reader.check(doc.get("operation") == "perform")
        return perform(db, actor, doc, legacy, point, signal)


def run(fd, root, actor, mode, point, *extra):
    # Identity and fault controls are inherited test capabilities, never RPC fields.
    signal = socket.socket(fileno=int(extra[0])) if extra else None
    if signal is not None:
        signal.settimeout(60.)
    try:
        with socket.socket(fileno=fd) as channel:
            while True:
                try:
                    doc, body, _ = wire.receive(channel)
                except (OSError, ValueError, EOFError):
                    return
                try:
                    reader.check(not body)
                    result = handle(root, actor, doc, mode == "legacy", point, signal)
                except (ValueError, OSError, KeyError, TypeError, OverflowError, sqlite3.Error, struct.error):
                    result = dict(status="blocked")
                channel.settimeout(2.)
                try:
                    wire.send(channel, result)
                except OSError:
                    return
                channel.settimeout(None)
    finally:
        if signal is not None:
            signal.close()


if __name__ == "__main__":
    run(int(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), *sys.argv[4:])
