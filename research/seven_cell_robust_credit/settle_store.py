"""One phase's durable scoring service. No model, candidate or selection inputs."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
from struct import Struct
import sys

from cache_tasks import PRICE,encoded,ref,require

WORD = Struct(">I")
READ = Struct(">II")
STEPS = {"A":range(6),"B":range(6,16),"C":range(16,17)}
CRASH = {"intent":71,"written":72,"committed":73}


def form(ids,slot,seq):
    i = seq//2
    role = "train" if seq<6 else "use" if seq==16 else ("candidate" if seq%2==0 else "parent")
    return f"S {slot} {i} {ids[slot][i]} {role} "


def token(data):
    return sha256(data).hexdigest()


def connect(path):
    db = sqlite3.connect(path,isolation_level=None)
    require(db.execute("PRAGMA journal_mode=DELETE").fetchone()==("delete",),"rollback mode")
    db.execute("PRAGMA synchronous=FULL")
    require(db.execute("PRAGMA synchronous").fetchone()==(2,),"sync")
    return db


def prepare(archive,native,mode,root):
    from deferred_owner import assign
    rows = assign(archive,native,mode)
    install(root,mode,rows,"ABC")


def install(root,mode,rows,phases,*,identify=ref):
    require(phases in ("ABC","AC","B") and len(rows)==8 and all(len(r)==9 for r in rows),"layout")
    keep = {seq//2 for phase in phases for seq in STEPS[phase]}
    require(all((t is not None)==(i in keep) for block in rows for i,t in enumerate(block)),"period")
    ids = [[identify(t) if t is not None else None for t in block] for block in rows]
    require(len({seq[i] for seq in ids for i in keep})==8*len(keep),"ids")
    root.mkdir()
    pins = {}
    for phase in phases:
        steps = STEPS[phase]
        folder = root/phase
        folder.mkdir()
        data = []
        with (folder/"current").open("xb") as out:
            for slot,block in enumerate(rows):
                for seq in steps:
                    task = block[seq//2]
                    data.append([form(ids,slot,seq),abs(task.x-task.y),task.x,token(WORD.pack(task.y))])
                    out.write(WORD.pack(task.y))
            out.flush()
            os.fsync(out.fileno())
        info = encoded([mode,phase,data])
        pins[phase] = token(info)
        with (folder/"questions").open("xb") as out:
            out.write(info)
        db = connect(folder/"ledger")
        try:
            db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE identity (pin TEXT NOT NULL);
                CREATE TABLE settlement (
                    position INTEGER PRIMARY KEY, action TEXT NOT NULL,
                    hit INTEGER, paid INTEGER, loss INTEGER,
                    CHECK((hit IS NULL AND paid IS NULL AND loss IS NULL) OR
                          (hit IS NOT NULL AND paid IS NOT NULL AND loss IS NOT NULL
                           AND hit IN (0,1) AND paid IN (0,1) AND loss>=0))
                );
            """)
            db.execute("INSERT INTO identity VALUES (?)",(pins[phase],))
            db.commit()
        finally:
            db.close()
        with (folder/"physical").open("xb"):
            pass
    with (root/"assignment").open("xb") as public:
        public.write(encoded(dict(mode=mode,pins=pins,ids=ids)))


class Store:
    def __init__(self,folder,pin,reader=None):
        info = (folder/"questions").read_bytes()
        require(pin==token(info),"wrong assignment")
        _,phase,self.questions = json.loads(info)
        require(phase==folder.name and len(self.questions)==8*len(STEPS[phase]),"phase")
        require((folder/"ledger").is_file(),"missing ledger")
        self.db = connect(folder/"ledger")
        try:
            require(self.db.execute("SELECT pin FROM identity").fetchall()==[(pin,)],"ledger identity")
            self.reader = reader
            if reader is None:
                self.data = (folder/"current").open("rb")
                self.audit = (folder/"physical").open("ab",buffering=0)
        except Exception:
            self.db.close()
            raise

    def close(self):
        self.db.close()
        if self.reader is None:
            self.data.close()
            self.audit.close()

    def score(self,index,action,stop=""):
        require(type(index)==int and 0<=index<len(self.questions) and stop in ("",*CRASH),"scope")
        prefix,error,x,digest = self.questions[index]
        require(action in (prefix+"read",prefix+"abstain"),"action identity")
        flag = int(action.endswith(" read"))
        db = self.db
        try:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT action,hit FROM settlement WHERE position=?",(index,)).fetchone()
            if row is None:
                end = db.execute("SELECT COUNT(*),COUNT(hit) FROM settlement").fetchone()
                require(end==(index,index),"non-contiguous decision")
                db.execute("INSERT INTO settlement(position,action) VALUES (?,?)",(index,action))
            else:
                require(row[0]==action,"different retry")
            db.commit()
            if stop=="intent":
                os._exit(CRASH[stop])
            db.execute("BEGIN IMMEDIATE")
            # Re-read inside the write transaction, including after races between connections.
            previous,hit = db.execute("SELECT action,hit FROM settlement WHERE position=?",(index,)).fetchone()
            require(previous==action,"reserved action")
            if hit is not None:
                db.commit()
                return [hit,"cached"]
            if flag:
                if self.reader is None:
                    y = WORD.unpack(os.pread(self.data.fileno(),WORD.size,index*WORD.size))[0]
                else:
                    y = self.reader(index,action)
                require(token(WORD.pack(y))==digest and abs(x-y)==error,"response")
                if self.reader is None:
                    require(self.audit.write(READ.pack(index,y))==READ.size,"audit")
                    os.fsync(self.audit.fileno())
            hit = int(flag==(error>PRICE))
            changed = db.execute("UPDATE settlement SET hit=?,paid=?,loss=? WHERE position=? AND hit IS NULL",
                                 (hit,flag,PRICE if flag else error,index))
            require(changed.rowcount==1,"duplicate charge")
            if stop=="written":
                os._exit(CRASH[stop])
            db.commit()
            if stop=="committed":
                os._exit(CRASH[stop])
            return [hit,"new"]
        except Exception:
            db.rollback()
            raise


def serve(folder,pin,reader=None):
    store = Store(folder,pin,reader)
    try:
        for line in sys.stdin.buffer:
            seq,action,stop = json.loads(line)
            hit,status = store.score(seq,action,stop)
            sys.stdout.buffer.write(encoded([action,hit,status]))
            sys.stdout.buffer.flush()
    finally:
        store.close()


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1]=="prepare":
        prepare(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],Path(sys.argv[5]))
    else:
        require(sys.argv[1]=="serve","role")
        serve(Path(sys.argv[2]),sys.argv[3])
