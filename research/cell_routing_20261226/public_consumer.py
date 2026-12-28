"""A local read-only menu on one fixed public fixture. No user or payment interface."""
from hashlib import sha256
from pathlib import Path
import os
import sqlite3
import struct
import sys

PIN="fe0235451ab4d4efbd520059376714728303346188cdde4c2504ac1eae7331e8"
HEADER=b"public-528c-S-01"
SIZE=1990
HEAD=64*60*8
RESULT=SIZE*2


class Denied(ValueError):
    pass


def require(condition,message):
    if not condition:
        raise Denied(message)


def unpack(path):
    raw=path.read_bytes()
    require(len(raw)==186918 and raw.startswith(HEADER) and sha256(raw).hexdigest()==PIN,"packet")
    offset=len(HEADER)+32
    return raw[offset:offset+60],raw[offset+60:-2*HEAD],raw[-2*HEAD:-HEAD],raw[-HEAD:]


def choose(encoded,inputs):
    # Transposed Q38 matrix, signed int8 features; all arithmetic here is exact integer.
    weights=list(struct.iter_unpack("<64q",encoded))
    require(len(weights)==60 and len(inputs)==SIZE*63,"shape")
    picks=bytearray()
    for vector in struct.iter_unpack("<63b",inputs):
        x=vector+(31,)
        top=None
        for a,w in enumerate(weights):
            value=sum(v*t for v,t in zip(x,w))*10**10-a*31*2**38
            if top is None or value>top:
                top=value
                index=a
        picks.append(index)
    return bytes(picks)


def dispatch(owner,actions):
    # Consume the routes, storing the local service and its menu-relative return index.
    require(set(owner)==set(range(18)) and len(actions)==SIZE,"menu")
    menus=[tuple(a for a,s in enumerate(owner) if s==i) for i in range(18)]
    receipt=bytearray()
    for a in actions:
        require(a<len(owner),"intent")
        service=owner[a]
        receipt.extend((service,menus[service].index(a)))
    return bytes(receipt)


def open_store(path):
    require(path.is_file(),"no database")
    db=sqlite3.connect(str(path),isolation_level=None,timeout=15)
    db.execute("PRAGMA synchronous=FULL")
    return db


def init(db,packet):
    owner,x,prior,_=unpack(packet)
    db.execute("CREATE TABLE session(id INTEGER PRIMARY KEY CHECK(id=1), epoch INTEGER, owner BLOB, "
               "inputs BLOB, prior BLOB, active BLOB)")
    db.execute("CREATE TABLE lease(id INTEGER PRIMARY KEY AUTOINCREMENT, epoch INTEGER, choices BLOB)")
    db.execute("CREATE TABLE history(id INTEGER PRIMARY KEY, epoch INTEGER, service_result BLOB)")
    db.execute("INSERT INTO session VALUES(1,0,?,?,?,NULL)",(owner,x,prior))


def apply(db,op,arg):
    epoch,active=db.execute("SELECT epoch, active IS NOT NULL FROM session WHERE id=1").fetchone()
    if op=="allow-public-s":
        require(not active,"already enabled")
        _,_,_,learned=unpack(Path(arg))
        db.execute("UPDATE session SET epoch=epoch+1,active=? WHERE id=1",(learned,))
        db.execute("DELETE FROM lease")
    elif op=="revoke":
        require(active and not arg,"not enabled")
        db.execute("UPDATE session SET epoch=epoch+1,active=NULL WHERE id=1")
        db.execute("DELETE FROM lease")
    elif op=="prepare":
        require(not arg,"unexpected input")
        x,w=db.execute("SELECT inputs,coalesce(active,prior) FROM session WHERE id=1").fetchone()
        return db.execute("INSERT INTO lease(epoch,choices) VALUES(?,?)",(epoch,choose(w,x))).lastrowid
    elif op in ("consume","crash-before-commit"):
        row=db.execute("SELECT choices FROM lease WHERE id=? AND epoch=?",(int(arg),epoch)).fetchone()
        require(row is not None,"expired or already consumed")
        owner=db.execute("SELECT owner FROM session WHERE id=1").fetchone()[0]
        result=dispatch(owner,row[0])
        db.execute("INSERT INTO history VALUES(?,?,?)",(int(arg),epoch,result))
        db.execute("DELETE FROM lease WHERE id=?",(int(arg),))
        if op=="crash-before-commit":
            # Test-only process death after both writes. No external side effects.
            os._exit(73)
    elif op=="status":
        require(not arg,"unexpected input")
        return [epoch,active,db.execute("SELECT count(*) FROM lease").fetchone()[0],
                db.execute("SELECT count(*) FROM history").fetchone()[0]]
    else:
        raise Denied("operation")


def run(path,op,arg=""):
    if op=="init":
        path.touch(mode=0o600,exist_ok=False)
    db=open_store(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        result=init(db,Path(arg)) if op=="init" else apply(db,op,arg)
        db.commit()
        return result
    finally:
        db.close()


if __name__=="__main__":
    import json
    try:
        print(json.dumps(run(Path(sys.argv[1]),*sys.argv[2:])))
    except Denied as exc:
        sys.exit("Denied "+str(exc))
