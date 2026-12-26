"""Two roles, disjoint database files. The test relay owns each inherited administrative connection."""
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import secrets
import socket
import sqlite3
import sys

from ..hidden_hot import wire

EXIT = 73


def check(ok):
    if not ok:
        raise PermissionError("invalid transition")


def seal(value):
    return sha256(value.encode("ascii")).hexdigest()


def install(path, choices, strict):
    """Called once by the trusted fixture. Executor receives no preselected actions."""
    check(not path.exists())
    db = sqlite3.connect(path)
    try:
        with db:
            db.execute("CREATE TABLE state(id INTEGER PRIMARY KEY CHECK(id=1),value TEXT NOT NULL)")
            db.execute("CREATE TABLE tickets(event TEXT PRIMARY KEY,actor INTEGER,slot INTEGER,"
                       "epoch INTEGER,choice INTEGER,token TEXT UNIQUE)")
            if choices is None:
                db.execute("CREATE TABLE effects(event TEXT PRIMARY KEY,epoch INTEGER,choice INTEGER)")
            else:
                db.execute("CREATE TABLE selections(epoch INTEGER,slot INTEGER,choice INTEGER,"
                           "PRIMARY KEY(epoch,slot))")
                db.executemany("INSERT INTO selections VALUES(?,?,?)",
                               ((n, i, int(x)) for n, group in enumerate(choices, 1) for i, x in enumerate(group)))
            state = dict(strict=strict, epoch=1, phase="live", move=None)
            db.execute("INSERT INTO state VALUES(1,?)", (json.dumps(state),))
    finally:
        db.close()


def control(move):
    return {k: move[k] for k in ("old", "new", "key")}


def plan(s):
    result = dict(phase=s["phase"], epoch=s["epoch"])
    move = s["move"]
    if s["phase"] == "waiting":
        result["dispatch"] = dict(control(move), op="stop", commitment=seal(move["secret"]))
    elif s["phase"] == "accepted":
        result["dispatch"] = dict(control(move), op="enable" if s["strict"] else "advance", proof=move["secret"])
    return result


def registration(db, s, event):
    op = event["op"]
    if op == "resume":
        return plan(s)
    if op == "begin":
        old = event["old"]
        check(type(old) is int and old == s["epoch"] and s["phase"] == "live")
        check(db.execute("SELECT 1 FROM selections WHERE epoch=?", (old+1,)).fetchone())
        s["move"] = dict(old=old, new=old+1, key=secrets.token_hex(16), secret=secrets.token_hex(16))
        if s["strict"]:
            s["phase"] = "waiting"
        else:
            # Deliberate broken control. Announces acceptance before informing the executor.
            s.update(phase="accepted", epoch=old+1)
        return plan(s)
    if op == "ack":
        move = s["move"]
        check(move is not None and control(event) == control(move))
        if event["kind"] == "stop":
            check(s["strict"])
            if s["phase"] == "waiting":
                s.update(epoch=move["new"], phase="accepted")
        else:
            check(event["kind"] == ("enable" if s["strict"] else "advance")
                  and s["phase"] in ("accepted", "live") and s["epoch"] == move["new"])
            s["phase"] = "live"
        return plan(s)
    check(op == "offer" and s["phase"] == "live" and event["epoch"] == s["epoch"])
    actor, slot, ref = event["actor"], event["slot"], event["event"]
    check(type(actor) is int and actor == 0 and type(slot) is int and isinstance(ref, str)
          and 0 < len(ref) <= 96 and type(event["epoch"]) is int)
    row = db.execute("SELECT choice FROM selections WHERE epoch=? AND slot=?", (s["epoch"], slot)).fetchone()
    check(row is not None)
    prior = db.execute("SELECT * FROM tickets WHERE event=?", (ref,)).fetchone()
    fields = ref, actor, slot, s["epoch"], row[0]
    if prior is None:
        token = secrets.token_hex(16)
        db.execute("INSERT INTO tickets VALUES(?,?,?,?,?,?)", (*fields, token))
    else:
        check(prior[:5] == fields)
        token = prior[5]
    return dict(op="install", event=ref, actor=actor, slot=slot, epoch=s["epoch"], choice=row[0], token=token)


def transition(s, event):
    op = event["op"]
    request = control(event)
    old, new = request["old"], request["new"]
    check(type(old) is int and type(new) is int and new == old+1 and bool(request["key"]))
    check(op in (("stop", "enable") if s["strict"] else ("advance",)))
    if op in ("stop", "advance"):
        commit = event["commitment"] if op == "stop" else seal(event["proof"])
        if old == s["epoch"] and s["phase"] == "live":
            s.update(epoch=new, phase="stopped" if op == "stop" else "live",
                     move=dict(request, commitment=commit))
        else:
            # Resending the last stop after activation cannot put it back in stopped state.
            check(s["epoch"] == new and s["move"] == dict(request, commitment=commit))
    else:
        check(s["epoch"] == new and s["move"] == dict(request, commitment=seal(event["proof"])))
        s["phase"] = "live"
    return dict(request, op="ack", kind=op)


def execution(db, s, event):
    op = event["op"]
    if op in ("stop", "enable", "advance"):
        return transition(s, event)
    if op == "audit":
        row = db.execute("SELECT epoch,choice FROM effects WHERE event=?", (event["event"],)).fetchone()
        return dict(effect=row)
    actor, ref, token = event["actor"], event["event"], event["token"]
    check(type(actor) is int and actor == 0 and isinstance(ref, str) and 0 < len(ref) <= 96
          and isinstance(token, str) and len(token) == 32)
    current = db.execute("SELECT * FROM tickets WHERE event=?", (ref,)).fetchone()
    if op == "install":
        check(s["phase"] == "live" and s["epoch"] == event["epoch"] and type(event["epoch"]) is int
              and type(event["slot"]) is int and type(event["choice"]) is int and 0 <= event["choice"] < 10)
        fields = ref, actor, event["slot"], s["epoch"], event["choice"], token
        if current is None:
            db.execute("INSERT INTO tickets VALUES(?,?,?,?,?,?)", fields)
        else:
            check(current == fields)
        return dict(status="prepared", epoch=s["epoch"])
    check(op == "perform" and current is not None and actor == current[1] and token == current[5])
    old = db.execute("SELECT epoch FROM effects WHERE event=?", (ref,)).fetchone()
    if old:
        return dict(status="recorded", epoch=old[0])
    check(s["phase"] == "live" and current[3] == s["epoch"])
    db.execute("INSERT INTO effects VALUES(?,?,?)", (ref, current[3], current[4]))
    return dict(status="applied", epoch=s["epoch"])


def apply(db, role, doc, cut=""):
    with db:
        db.execute("BEGIN IMMEDIATE")
        raw, = db.execute("SELECT value FROM state WHERE id=1").fetchone()
        state = json.loads(raw)
        if doc["op"] == "inspect":
            result = dict(epoch=state["epoch"], phase=state["phase"],
                          peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            for name in (("tickets", "effects") if role == "executor" else ("tickets",)):
                result[name] = db.execute("SELECT count(*) FROM "+name).fetchone()[0]
        else:
            result = (registration if role == "registry" else execution)(db, state, doc)
        after = json.dumps(state)
        if after != raw:
            db.execute("UPDATE state SET value=? WHERE id=1", (after,))
        if cut == "before":
            os._exit(EXIT)
    if cut == "after":
        os._exit(EXIT)
    return result


def run(fd, role, path):
    check(role in ("registry", "executor"))
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=rw", uri=True)
    try:
        db.execute("PRAGMA synchronous=FULL")
        check(db.execute("PRAGMA journal_mode=DELETE").fetchone()[0] == "delete")
        with socket.socket(fileno=fd) as channel:
            while True:
                try:
                    doc, body, _ = wire.receive(channel)
                except EOFError:
                    return
                try:
                    check(not body and type(doc) is dict)
                    # Faults and all protocol messages belong to the trusted harness connection.
                    result = apply(db, role, doc, doc.pop("_cut", ""))
                except (OSError, ValueError, sqlite3.Error, TypeError, KeyError, OverflowError):
                    result = dict(status="blocked")
                wire.send(channel, result)
    finally:
        db.close()


if __name__ == "__main__":
    run(int(sys.argv[1]), sys.argv[2], Path(sys.argv[3]))
