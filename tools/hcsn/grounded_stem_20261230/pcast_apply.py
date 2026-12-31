"""Fresh process per command. This is an isolated audit replay only."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json
import os
import sqlite3
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from regional_mobile import parse,REGIONS

ONLY="e67eafa0ca1427b1b5cc37128858373a927589ddfa3d914dbfea2c07aab5a75c"
PATH=Path.cwd()/"receiver.sqlite"


def need(ok,why):
    if not ok:
        raise ValueError(why)


def view(db):
    need(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"integrity")
    ticket=db.execute("SELECT plan,phase FROM permit").fetchall()
    need(len(ticket)==1 and ticket[0][0]==ONLY,"ticket")
    balances=db.execute("SELECT region,n FROM ledger ORDER BY region").fetchall()
    undo=db.execute("SELECT region,old,goal FROM journal ORDER BY region").fetchall()
    return dict(phase=ticket[0][1],rows=balances,journal=undo)


def check_and_write(db,kind,body):
    order=parse(body)
    if sha256(body).hexdigest()!=ONLY:
        return "not authorized"
    before=[(k,x) for k,(x,_) in order.items()]
    after=[(k,y) for k,(_,y) in order.items()]
    records=[(k,x,y) for k,(x,y) in order.items()]
    phase=0 if kind=="apply" else 1
    db.execute("BEGIN IMMEDIATE")
    state=view(db)
    if state["phase"]!=phase:
        db.rollback()
        return "spent"
    if state["rows"]!=(before if phase==0 else after) or state["journal"]!=([] if phase==0 else records):
        db.rollback()
        return "conflict"
    if phase==0:
        db.executemany("INSERT INTO journal VALUES(?,?,?)",records)
    for key,old,new in (records if phase==0 else state["journal"]):
        x,y=(old,new) if phase==0 else (new,old)
        need(db.execute("UPDATE ledger SET n=? WHERE region=? AND n=?",(y,key,x)).rowcount==1,"CAS")
    if phase==1:
        need(db.execute("DELETE FROM journal").rowcount==6,"undo")
    need(db.execute("UPDATE permit SET phase=phase+1 WHERE plan=? AND phase=?",(ONLY,phase)).rowcount==1,
         "fence")
    db.commit()
    # Deliberate death between committed application and reply.
    os._exit(77+phase)


def main(kind,body):
    if kind=="init":
        need(not body and not PATH.exists(),"scratch")
        with closing(sqlite3.connect(PATH,isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE permit(plan TEXT PRIMARY KEY,phase INTEGER CHECK(phase BETWEEN 0 AND 2))")
            db.execute("INSERT INTO permit VALUES(?,0)",(ONLY,))
            db.execute("CREATE TABLE ledger(region TEXT PRIMARY KEY,n INTEGER NOT NULL)")
            db.execute("CREATE TABLE journal(region TEXT PRIMARY KEY,old INTEGER NOT NULL,goal INTEGER NOT NULL)")
            db.executemany("INSERT INTO ledger VALUES(?,100)",[(k,) for k in REGIONS])
            db.commit()
        return "ready"
    need(kind in ("inspect","apply","undo"),"action")
    mode="ro" if kind=="inspect" else "rw"
    with closing(sqlite3.connect(PATH.as_uri()+"?mode="+mode,uri=True,isolation_level=None)) as db:
        if kind=="inspect":
            need(not body,"read")
            db.execute("BEGIN")
            return view(db)
        db.execute("PRAGMA synchronous=FULL")
        return check_and_write(db,kind,body)


if __name__=="__main__":
    if not Path.cwd().name.startswith("pcast-") or not Path(".pcast-job").is_file():
        raise RuntimeError("use pcast.py in a private run")
    print(json.dumps(main(sys.argv[1],sys.stdin.buffer.read(4097)),sort_keys=True))
