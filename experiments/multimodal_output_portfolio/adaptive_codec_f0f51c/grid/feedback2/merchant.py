"""Local two-store experiment. The supplier can replay a committed sale after a lost reply."""

import json
import os
from pathlib import Path
import sqlite3
import sys

import decision
import stage


DDL="""
CREATE TABLE setting(id INTEGER PRIMARY KEY CHECK(id=1), binding TEXT NOT NULL,
                     manifest TEXT NOT NULL, policy TEXT NOT NULL);
CREATE TABLE sale(request INTEGER NOT NULL, seq INTEGER NOT NULL CHECK(seq IN (0,1)),
                  channel INTEGER NOT NULL CHECK(channel IN (1,2)),
                  units INTEGER NOT NULL CHECK(units=1), body BLOB NOT NULL,
                  witness TEXT NOT NULL, PRIMARY KEY(request,seq));
"""


def create(root,binding,tag,policy):
    path=root/"merchant.db"
    with path.open("xb"):
        pass
    db=sqlite3.connect(path)
    try:
        with db:
            db.executescript("PRAGMA synchronous=FULL; BEGIN IMMEDIATE;"+DDL)
            db.execute("INSERT INTO setting VALUES(1,?,?,?)",(binding,tag,policy))
    finally:
        db.close()


def admitted(root,binding,i,seq,channel):
    if (type(i) is not int or i<0 or type(seq) is not int or seq not in (0,1)
        or type(channel) is not int or channel not in (1,2)):
        raise ValueError("invalid request")
    caller=sqlite3.connect((root/"caller.db").resolve().as_uri()+"?mode=ro",uri=True)
    try:
        caller.execute("BEGIN")
        if caller.execute("SELECT * FROM run").fetchall()!=[(1,binding)]:
            raise ValueError("wrong caller")
        record=caller.execute("SELECT code,amount FROM orders WHERE request=? AND seq=?",(i,seq))
        order=record.fetchone()
        if (not order or order[1]!=1 or order[0]&3!=channel or order[0]>>8!=seq+1
            or (order[0]>>4)&15):
            raise ValueError("no committed purchase")
        return order[0]
    finally:
        caller.close()


def deliver(root,media,binding,i,seq,channel,*,cut=""):
    # A trusted caller retains durable orders while this binding is active.
    code=admitted(root,binding,i,seq,channel)
    db=sqlite3.connect((root/"merchant.db").resolve().as_uri()+"?mode=rw",uri=True,
                       isolation_level=None,timeout=20)
    try:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        b,tag,policy=db.execute("SELECT binding,manifest,policy FROM setting WHERE id=1").fetchone()
        if b!=binding:
            raise ValueError("wrong ledger")
        info=decision.canonical([binding,tag,policy,i,seq,channel,code])
        entry=db.execute("SELECT channel,units,body,witness FROM sale WHERE request=? AND seq=?",
                         (i,seq)).fetchone()
        if entry is None:
            port=stage.Provider(media,tag,policy)
            try:
                data=port.read(i,seq,channel)
            finally:
                port.close()
            db.execute("INSERT INTO sale VALUES(?,?,?,1,?,?)",
                       (i,seq,channel,data,decision.digest(info,data)))
            if cut=="merchant_pre":
                os._exit(74)
        else:
            sold,amount,data,witness=entry
            if sold!=channel or amount!=1 or witness!=decision.digest(info,data):
                raise ValueError("receipt mismatch")
        db.commit()
        if cut=="merchant_post":
            os._exit(75)
        # An empty payload is a paid failure. It has a durable row too.
        return (entry is not None),data
    finally:
        db.close()


if __name__=="__main__":
    os.umask(0o077)
    obj=json.load(sys.stdin)
    root=Path(sys.argv[1])
    media=Path(sys.argv[2])
    hit,data=deliver(root,media,**obj)
    sys.stdout.buffer.write(bytes([int(hit)])+data)
