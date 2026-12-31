"""An isolated local application. The only effect is a record plus a counter in one SQLite DB."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":")).encode("ascii")


def sha(x):
    return sha256(canonical(x)).hexdigest()


def initialize(db, proof):
    db.execute("CREATE TABLE head (label TEXT, seq INTEGER, state BLOB, count INTEGER)")
    db.execute("CREATE TABLE effects (seq INTEGER PRIMARY KEY, token TEXT UNIQUE, receipt BLOB)")
    db.execute("CREATE TABLE inputs (seq INTEGER PRIMARY KEY, event TEXT)")
    db.executemany("INSERT INTO inputs VALUES (?,?)", enumerate(proof["events"], 4))
    db.execute("INSERT INTO head VALUES (?,?,?,0)", (sha(proof["root"]), 3, canonical(proof["state"])))
    return "initialized"


def apply(db, proof, mode):
    head, seq, data, count = db.execute("SELECT * FROM head").fetchone()
    proposal = proof["candidate"]
    parent = proposal["context"][:2]
    if head != sha(parent):
        return "wrong origin"
    # The independently computed decision is supplied by the trusted local coordinator.
    if (proposal["state"] != proof["state"] or proposal["total"] != proof["total"]
            or proposal["context"] != proof["context"] or proposal["seq"] != proof["context"][4]):
        return "mismatch"
    n = proposal["seq"]
    ticket = sha([head, n])
    old = db.execute("SELECT receipt FROM effects WHERE token=?", (ticket,)).fetchone()
    body = canonical(proof)
    if old:
        return "replayed" if old[0] == body else "conflict"
    owner = db.execute("SELECT event FROM inputs WHERE seq=?", (n,)).fetchone()
    if owner != (proposal["context"][3],):
        return "not requested"
    if n != seq + 1 or sha256(data).hexdigest() != proposal["context"][2]:
        return "wrong predecessor"
    db.execute("INSERT INTO effects VALUES (?,?,?)", (n, ticket, body))
    db.execute("UPDATE head SET state=?, seq=?, count=?", (canonical(proposal["state"]), n, count+1))
    if mode == "interrupt":
        os._exit(74)
    return "committed"


if __name__ == "__main__":
    if not __debug__ or Path.cwd().parent != Path(__file__).resolve().parent:
        sys.exit("not the test workspace")
    mode = sys.argv[1]
    assert mode in ("init", "normal", "interrupt", "lost_ack")
    proof = json.load(sys.stdin)
    db = sqlite3.connect("trial.sqlite3", timeout=30)
    db.execute("PRAGMA synchronous=FULL")
    db.execute("BEGIN IMMEDIATE")
    response = initialize(db, proof) if mode == "init" else apply(db, proof, mode)
    db.commit()
    if mode == "lost_ack" and response == "committed":
        os._exit(75)
    db.close()
    print(response)
