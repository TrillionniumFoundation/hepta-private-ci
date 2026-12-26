"""One local research model and its version ledger. Caller supplies checked receipts."""
import json
import os
from pathlib import Path
import sqlite3
import sys


def db(path,create=False):
    uri = Path(path).resolve().as_uri()+"?mode="+("rwc" if create else "rw")
    c = sqlite3.connect(uri,uri=True,timeout=30,isolation_level=None)
    c.execute("PRAGMA synchronous=FULL")
    return c


def initialize(path,parent):
    if len(parent)!=32:
        raise ValueError("four words")
    with Path(path).open("xb"):
        pass
    c = db(path,True)
    try:
        c.execute("BEGIN IMMEDIATE")
        c.execute("CREATE TABLE actor(single INTEGER PRIMARY KEY CHECK(single=1),"
                  "version INTEGER NOT NULL CHECK(version>=0),words BLOB NOT NULL CHECK(length(words)=32))")
        c.execute("CREATE TABLE history(logical TEXT PRIMARY KEY,payload TEXT NOT NULL,"
                  "new_version INTEGER UNIQUE NOT NULL)")
        c.execute("INSERT INTO actor VALUES(1,0,?)",(parent,))
        c.execute("COMMIT")
    finally:
        c.close()


def state(path):
    c = db(path)
    try:
        c.execute("BEGIN")
        version,words = c.execute("SELECT version,words FROM actor WHERE single=1").fetchone()
        transitions = c.execute("SELECT payload,new_version FROM history ORDER BY new_version").fetchall()
        return version,words,[(json.loads(v),n) for v,n in transitions]
    finally:
        c.close()


def deliver(c,logical,op,cut=None):
    if not isinstance(logical,str) or not logical or set(op)!={"before","after","version","origin"}:
        raise ValueError("contract")
    n = op["version"]
    old,new = bytes.fromhex(op["before"]),bytes.fromhex(op["after"])
    if (type(n) is not int or not 0<=n<2**63-1 or len(old)!=32 or len(new)!=32 or
            old==new or old[24:]!=new[24:] or not isinstance(op["origin"],str) or not op["origin"]):
        raise ValueError("invalid change")
    encoded = json.dumps(op,sort_keys=True,separators=(",",":"))
    c.execute("BEGIN IMMEDIATE")
    try:
        prior = c.execute("SELECT payload,new_version FROM history WHERE logical=?",(logical,)).fetchone()
        if prior is not None:
            return ["duplicate",prior[1]] if encoded==prior[0] else ["conflict",None]
        count = c.execute("UPDATE actor SET version=?,words=? WHERE single=1 AND version=? AND words=?",
                          (n+1,new,n,old)).rowcount
        if count!=1:
            return ["stale",None]
        if cut=="updated":
            os._exit(73)
        c.execute("INSERT INTO history VALUES(?,?,?)",(logical,encoded,n+1))
        if cut=="inserted":
            os._exit(73)
        c.execute("COMMIT")
        if cut=="committed":
            os._exit(73)
        return ["applied",n+1]
    finally:
        if c.in_transaction:
            c.execute("ROLLBACK")


if __name__=="__main__":
    with_input = json.loads(sys.stdin.readline())
    conn = db(sys.argv[1])
    try:
        print("ready",flush=True)
        if sys.stdin.readline()!="go\n":
            raise ValueError("no start")
        print(json.dumps(deliver(conn,*with_input)),flush=True)
    finally:
        conn.close()
