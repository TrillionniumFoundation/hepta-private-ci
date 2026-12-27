"""A dedicated durable provider. An unobservable read has to stay unresolved."""
from contextlib import closing,contextmanager
import fcntl
import json
import os
from pathlib import Path
import sqlite3
from struct import iter_unpack
import sys

from cache_tasks import PRICE,encoded,require
from settle_group import transaction
from settle_store import READ,WORD,token

POINT = {"armed":101,"read":102,"appended":103,"synced":104,"inserted":105,"reply":106}


class Unresolved(RuntimeError):
    """A committed permission exists but a full observation cannot be demonstrated."""


def connect(folder):
    db = sqlite3.connect((folder/"debits").resolve().as_uri()+"?mode=rw",uri=True,
                         isolation_level=None,timeout=12)
    try:
        require(db.execute("PRAGMA journal_mode=WAL").fetchone()==("wal",),"WAL")
        db.execute("PRAGMA synchronous=FULL")
        require(db.execute("PRAGMA synchronous").fetchone()==(2,),"FULL")
        return db
    except BaseException:
        db.close()
        raise


def prepare(folder,pin):
    # Install in a fresh private experiment only. There is no conversion from a used ledger.
    require((folder/"physical").stat().st_size==0 and token((folder/"questions").read_bytes())==pin,
            "fresh installation")
    with closing(connect(folder)) as db,transaction(db):
        require(db.execute("SELECT pin FROM origin").fetchall()==[(pin,)] and
                db.execute("SELECT COUNT(*) FROM response").fetchone()==(0,),"fresh origin")
        db.execute("CREATE TABLE permission (id INTEGER PRIMARY KEY CHECK (id=1),"
                   "position INTEGER NOT NULL,action TEXT NOT NULL,offset INTEGER NOT NULL)")


@contextmanager
def own(log):
    fcntl.flock(log,fcntl.LOCK_EX)
    try:
        yield
    finally:
        fcntl.flock(log,fcntl.LOCK_UN)


def boundary(point,stop):
    if point==stop:
        os._exit(POINT[point])


class Owner:
    """One instance per worker. All workers cooperate on one phase and one physical file."""
    def __init__(self,folder,pin):
        require((folder/"physical").is_file(),"missing evidence")
        info = (folder/"questions").read_bytes()
        require(token(info)==pin,"pin")
        _,phase,self.questions = json.loads(info)
        require(folder.name==phase,"wrong phase")
        self.folder,self.pin = folder,pin
        self.db = connect(folder)
        try:
            self.log = os.open(folder/"physical",os.O_RDWR|os.O_APPEND)
            try:
                self.intents = sqlite3.connect((folder/"ledger").resolve().as_uri()+"?mode=ro",uri=True,
                                               isolation_level=None)
            except BaseException:
                os.close(self.log)
                raise
        except BaseException:
            self.db.close()
            raise
        self.reads = self.repairs = 0

    def close(self):
        self.intents.close()
        os.close(self.log)
        self.db.close()

    def evidence(self):
        size = os.fstat(self.log).st_size
        require(size<=len(self.questions)*READ.size,"physical size")
        if size%READ.size:
            raise Unresolved("partial observation")
        blob = os.pread(self.log,size,0)
        require(len(blob)==size,"log length")
        ordered = list(iter_unpack(">II",blob))
        observed = dict(ordered)
        require(len(observed)==len(ordered),"duplicate observation")
        return ordered,observed

    def call(self,i,action,stop=""):
        require(type(i)==int and 0<=i<len(self.questions) and (not stop or stop in POINT),"position")
        tag,err,x,stamp = self.questions[i]
        require(action==tag+"read","operation")
        db = self.db
        with own(self.log):
            require(self.intents.execute("SELECT pin FROM identity").fetchall()==[(self.pin,)],"phase")
            row = self.intents.execute("SELECT action,paid FROM settlement WHERE position=?",(i,)).fetchone()
            require(row in ((action,None),(action,1)),"no paid intent")
            with transaction(db):
                require(db.execute("SELECT pin FROM origin").fetchall()==[(self.pin,)],"assignment")
                pending = db.execute("SELECT position,action,offset FROM permission").fetchall()
                require(len(pending)<=1,"permission")
                seq,obs = self.evidence()
                count = db.execute("SELECT COUNT(*) FROM response").fetchone()[0]
                require(count<=len(seq)<=count+len(pending),"observation ledger length")
                if pending:
                    j,u,off = pending[0]
                    require(off==count*READ.size and 0<=j<len(self.questions) and
                            u==self.questions[j][0]+"read" and j not in dict(seq[:count]),"pending prefix")
                    if len(seq)>count:
                        require(seq[-1][0]==j,"orphan binding")
                previous = db.execute("SELECT action,value,price FROM response WHERE position=?",(i,)).fetchone()
                if previous is not None:
                    line,y,fee = previous
                    require(line==action and obs.get(i)==y and fee==PRICE and
                            token(WORD.pack(y))==stamp and abs(x-y)==err,"receipt mismatch")
                    db.execute("UPDATE response SET replies=replies+1 WHERE position=?",(i,))
                    return [self.pin,i,action,y,True]
                require(row[1] is None,"lost confirmed record")
                if pending:
                    if pending[0][:2]!=(i,action) or len(seq)==count:
                        raise Unresolved("pending source operation")
                    y = obs[i]
                    require(token(WORD.pack(y))==stamp and abs(x-y)==err,"inconsistent observation")
                    self.repairs += 1
                    os.fsync(self.log)
                else:
                    require(i not in obs,"unowned read")
                    db.execute("INSERT INTO permission VALUES (1,?,?,?)",(i,action,count*READ.size))
            if not pending:
                boundary("armed",stop)
                with (self.folder/"current").open("rb") as fp:
                    y = WORD.unpack(os.pread(fp.fileno(),WORD.size,i*WORD.size))[0]
                self.reads += 1
                boundary("read",stop)
                require(token(WORD.pack(y))==stamp and abs(x-y)==err,"source value")
                require(os.write(self.log,READ.pack(i,y))==READ.size,"incomplete log")
                boundary("appended",stop)
                os.fsync(self.log)
                boundary("synced",stop)
            with transaction(db):
                changed = db.execute("DELETE FROM permission WHERE id=1 AND position=? AND action=? AND offset=?",
                                     (i,action,count*READ.size))
                require(changed.rowcount==1,"stale permission")
                db.execute("INSERT INTO response VALUES (?,?,?,?,1)",(i,action,y,PRICE))
                boundary("inserted",stop)
            boundary("reply",stop)
            return [self.pin,i,action,y,bool(pending)]


if __name__=="__main__":
    os.umask(0o077)
    folder,pin,index,action,stop = sys.argv[1:]
    with closing(Owner(Path(folder),pin)) as owner:
        sys.stdout.buffer.write(encoded(owner.call(int(index),action,stop)))
