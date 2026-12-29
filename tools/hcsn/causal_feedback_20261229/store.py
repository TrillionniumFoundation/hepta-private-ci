"""One local HIA ticket owner backed by SQLite. No external actions or delivery."""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
CONTROL=HERE.with_name("causal_control_20261229")
PIN="45027869e43c9cf717c579819fcfea0ee5581b8177784869506ff6ddc1515309"
OBSERVER="local:commit-prefix-v1"


def sha(data):
    return sha256(data).hexdigest()


def require(ok,why):
    if not ok:
        raise ValueError(why)


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


saved=(CONTROL/"RESULT.json").read_bytes()
require(sha(saved)==PIN,"control pin")
EXPECTED=json.loads(saved)
for n,d in EXPECTED["source"].items():
    require(sha((CONTROL/n).read_bytes())==d,"control dependency")
sys.path.insert(0,str(CONTROL))
from run import Control, parse, request

SCHEMA="""
CREATE TABLE meta(root TEXT NOT NULL PRIMARY KEY);
CREATE TABLE streams(
 source TEXT PRIMARY KEY, generation INTEGER NOT NULL CHECK(generation IN (1,2)),
 tick INTEGER NOT NULL CHECK(tick BETWEEN 0 AND 2), revoked INTEGER NOT NULL CHECK(revoked IN (0,1))
) STRICT;
CREATE TABLE tickets(
 id TEXT PRIMARY KEY, source TEXT NOT NULL REFERENCES streams,
 generation INTEGER NOT NULL, tick INTEGER NOT NULL, candidate INTEGER NOT NULL CHECK(candidate BETWEEN 0 AND 4),
 payload BLOB NOT NULL CHECK(length(payload)=144),
 status TEXT NOT NULL CHECK(status IN ('pending','abstain','settled','advanced','upgraded','revoked')),
 UNIQUE(source,tick)
) STRICT;
CREATE UNIQUE INDEX one_pending ON tickets(source) WHERE status='pending';
CREATE TABLE operations(
 op_id TEXT PRIMARY KEY, request BLOB NOT NULL, receipt TEXT NOT NULL UNIQUE
) STRICT;
CREATE TABLE observations(
 ticket TEXT PRIMARY KEY REFERENCES tickets, op_id TEXT NOT NULL UNIQUE REFERENCES operations,
 observer TEXT NOT NULL CHECK(observer='local:commit-prefix-v1'),
 outcome INTEGER NOT NULL CHECK(outcome IN (0,1))
) STRICT;
"""


def open_db(path,timeout):
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=rw",uri=True,isolation_level=None,timeout=timeout)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA synchronous=FULL")
    require(db.execute("PRAGMA journal_mode").fetchone()==("wal",),"journal mode")
    return db


def bootstrap(path,items,root):
    require(sha(canonical(items))==root,"catalog pin")
    with path.open("xb"):
        pass
    db=sqlite3.connect(path,isolation_level=None)
    try:
        require(db.execute("PRAGMA journal_mode=WAL").fetchone()==("wal",),"WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript("BEGIN IMMEDIATE;"+SCHEMA)
        db.execute("INSERT INTO meta VALUES(?)",(root,))
        db.executemany("INSERT INTO streams VALUES(?,1,0,0)",((s,) for s in items))
        db.execute("COMMIT")
    finally:
        db.close()


def ticket_id(root,source,gen,tick,blob):
    return sha(canonical([root,source,gen,tick])+blob)


def command(op_id,kind,source,gen,tick,**fields):
    return dict(op_id=op_id,kind=kind,source=source,generation=gen,tick=tick,**fields)


def validate(q):
    basic={"op_id","kind","source","generation","tick"}
    require(type(q) is dict and type(q.get("op_id")) is str and
            re.fullmatch(r"[A-Za-z0-9_.:-]{1,100}",q["op_id"]),"operation id")
    kind=q.get("kind")
    require(kind in ("route","feedback","upgrade","revoke"),"command")
    extra={"observer","ticket","candidate","outcome"} if kind=="feedback" else set()
    require(set(q)==basic|extra and type(q["source"]) is str and
            type(q["generation"]) is int and type(q["tick"]) is int,"request schema")
    if extra:
        require(type(q["ticket"]) is str and re.fullmatch(r"[a-f0-9]{64}",q["ticket"])
                and type(q["candidate"]) is int and 0<=q["candidate"]<4 and
                type(q["outcome"]) is int and q["outcome"] in (0,1),"feedback schema")
        require(q["observer"]==OBSERVER,"unknown observer")


class Store:
    def __init__(self,path,items,root,hia,timeout=5):
        data=canonical(items)
        require(sha(data)==root,"catalog pin")
        self.items=json.loads(data)
        self.root=root
        self.hia=hia
        self.db=open_db(path,timeout)
        try:
            self.db.execute("BEGIN")
            require(self.db.execute("SELECT root FROM meta").fetchall()==[(root,)],"database binding")
            require(self.db.execute("PRAGMA quick_check").fetchall()==[("ok",)] and
                    not self.db.execute("PRAGMA foreign_key_check").fetchall(),"database integrity")
            require(set(self.items)=={r[0] for r in self.db.execute("SELECT source FROM streams")},
                    "source inventory")
            self.audit()
            self.db.execute("COMMIT")
        except BaseException:
            self.db.close()
            raise

    def audit(self):
        rows=self.db.execute("""
        SELECT t.id,t.source,t.generation,t.tick,t.payload,t.status,t.candidate,
               s.generation,s.tick,s.revoked,o.ticket,o.outcome FROM tickets t
        JOIN streams s USING(source) LEFT JOIN observations o ON t.id=o.ticket
        """)
        for token,src,gen,tick,payload,status,choice,g,t,rev,obs,outcome in rows:
            msg=parse(payload)
            require(msg[0]==0 and msg[8]==choice and (choice==4)==(status=="abstain"),"ticket")
            require(msg[10]==int(status not in ("settled","abstain")),"pending bit")
            require((obs is not None)==(status=="settled"),"observation pairing")
            if status=="settled":
                require(outcome==int(choice==self.items[src]["label"]),"outcome")
                payload=payload[:80]+(1).to_bytes(8,"little")+payload[88:]
            require(ticket_id(self.root,src,gen,tick,payload)==token,"ticket identity")
            if status=="pending":
                require((g,t,rev)==(gen,tick,0),"pending frontier")

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.db.close()

    def pending(self,src):
        """Expose only a currently pending local proposal. No execution path."""
        return self.db.execute("""
        SELECT t.id,t.candidate,t.generation,t.tick FROM tickets t JOIN streams s USING(source)
        WHERE t.source=? AND t.status='pending' AND s.revoked=0
              AND t.generation=s.generation AND t.tick=s.tick""",(src,)).fetchone()

    def submit(self,request_data,*,test_hook=None):
        # Hooks only let the tests kill an isolated process at a precise boundary.
        validate(request_data)
        raw=canonical(request_data)
        q=json.loads(raw)
        db=self.db
        db.execute("BEGIN IMMEDIATE")
        try:
            old=db.execute("SELECT request,receipt FROM operations WHERE op_id=?",(q["op_id"],)).fetchone()
            if old:
                require(old[0]==raw,"conflicting retry")
                db.execute("COMMIT")
                return dict(duplicate=True,receipt=old[1])
            src=q["source"]
            row=db.execute("SELECT generation,tick,revoked FROM streams WHERE source=?",(src,)).fetchone()
            require(row is not None,"unknown source")
            g,t,r=row
            require(not r,"revoked")
            require(g==q["generation"],"stale generation")
            kind=q["kind"]
            require(q["tick"]==t+int(kind=="route"),"stale tick")
            if kind=="route":
                require(t<2,"end")
                result=self._route(src,g,t+1)
            elif kind=="feedback":
                result=self._observe(q)
            elif kind=="upgrade":
                require((g,t)==(1,1),"cutover")
                db.execute("UPDATE streams SET generation=2 WHERE source=?",(src,))
                db.execute("UPDATE tickets SET status='upgraded' WHERE source=? AND status='pending'",(src,))
                result="upgraded"
            else:
                db.execute("UPDATE streams SET revoked=1 WHERE source=?",(src,))
                db.execute("UPDATE tickets SET status='revoked' WHERE source=? AND status='pending'",(src,))
                result="revoked"
            receipt=sha(canonical([self.root,q,result,"DENY_ALL"]))
            db.execute("INSERT INTO operations VALUES(?,?,?)",(q["op_id"],raw,receipt))
            if kind=="feedback":
                db.execute("INSERT INTO observations VALUES(?,?,?,?)",
                           (q["ticket"],q["op_id"],q["observer"],q["outcome"]))
            if test_hook:
                test_hook("before")
            db.execute("COMMIT")
            if test_hook:
                test_hook("after")
            return dict(duplicate=False,receipt=receipt)
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise

    def _route(self,src,g,t):
        db=self.db
        event=self.items[src]["events"][f"{g}.{t}"]
        frame=tuple(event["frame"])
        q=request(frame[:7],available=event["mask"])
        result=self.hia.route(frame,q)
        values=parse(result.raw)
        require(values[:3]==(0,1,5) and values[10]==int(values[8]<4),"native receipt")
        token=ticket_id(self.root,src,g,t,result.raw)
        status="pending" if values[10] else "abstain"
        db.execute("UPDATE tickets SET status='advanced' WHERE source=? AND status='pending'",(src,))
        db.execute("INSERT INTO tickets VALUES(?,?,?,?,?,?,?)",
                   (token,src,g,t,values[8],result.raw,status))
        db.execute("UPDATE streams SET tick=? WHERE source=?",(t,src))
        return token

    def _observe(self,q):
        src,g,t=q["source"],q["generation"],q["tick"]
        expected=(q["ticket"],q["candidate"],g,t)
        require(self.pending(src)==expected,"not pending")
        token=q["ticket"]
        blob=self.db.execute("SELECT payload FROM tickets WHERE id=?",(token,)).fetchone()[0]
        require(ticket_id(self.root,src,g,t,blob)==token,"ticket identity")
        item=self.items[src]
        # The observer is local and deterministic. Do not accept a self-reported result.
        require(q["outcome"]==int(q["candidate"]==item["label"]),"outcome mismatch")
        live=tuple(item["events"][f"{g}.{t}"]["frame"][:7])
        ticket=ct.create_string_buffer(blob,len(blob))
        self.hia.settle(ticket,live,(*live,q["candidate"],q["outcome"]),True)
        changed=self.db.execute("""UPDATE tickets SET payload=?,status='settled'
                    WHERE id=? AND status='pending'""",(ticket.raw,token))
        require(changed.rowcount==1,"stale proposal")
        return sha(ticket.raw)
