"""Atomic intent and score visibility for a fixed ten-action B panel, with a separate payer."""
from contextlib import contextmanager
import os

from cache_tasks import PRICE,require
from settle_store import Store,WORD,token

EXIT = {"reserved":91,"intent":92,"first":93,"paid":94,"half":95,"committed":96}
SIZE = 10


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


class Group(Store):
    def __init__(self,folder,pin,reader):
        require(folder.name=="B" and callable(reader),"separate B reader")
        super().__init__(folder,pin,reader)

    def score(self,*args,**kwargs):
        raise ValueError("only complete panels")

    def _status(self,base,steps):
        # A completed prefix may be followed by one all-pending suffix.
        db = self.db
        rows = db.execute("SELECT position,action,hit,paid,loss FROM settlement ORDER BY position").fetchall()
        n = len(rows)
        require(base<=n<=80 and n%SIZE==0 and [r[0] for r in rows]==list(range(n)),"prefix")
        require(all(r[2] is not None for r in rows[:base]),"unfinished prefix")
        if base==n:
            return "absent"
        existing = rows[base:base+SIZE]
        require([r[:2] for r in existing]==[(i,a) for i,a,*_ in steps],"different retry")
        if all(r[2] is None for r in existing):
            require(n==base+SIZE,"middle pending")
            return "pending"
        expected = [(i,a,hit,f,cost) for i,a,f,hit,cost in steps]
        require(existing==expected,"partial or inconsistent scores")
        return "cached"

    def settle(self,slot,actions,stop=""):
        require(type(slot)==int and slot in range(8) and stop in ("",*EXIT),"B scope")
        require(type(actions)==list and len(actions)==SIZE,"complete actions")
        def boundary(name):
            if name==stop:
                os._exit(EXIT[name])
        base = slot*SIZE
        steps = []
        for j,action in enumerate(actions):
            i = base+j
            tag,err,_,_ = self.questions[i]
            require(type(action)==str and action in (tag+"read",tag+"abstain"),"action")
            f = int(action==tag+"read")
            if j:
                require(f==(0 if j%2 else steps[0][2]),"policy")
            steps.append((i,action,f,int(f==(err>PRICE)),PRICE if f else err))
        bits = [row[3] for row in steps]
        db = self.db
        with transaction(db):
            status = self._status(base,steps)
            if status=="cached":
                return bits,status
            if status=="absent":
                db.executemany("INSERT INTO settlement(position,action) VALUES (?,?)",
                               [(i,a) for i,a,*_ in steps])
            boundary("reserved")
        boundary("intent")
        with transaction(db):
            status = self._status(base,steps)
            if status=="cached":
                return bits,status
            require(status=="pending","missing intent")
            for i,action,flag,_,_ in steps:
                if flag:
                    _,err,x,stamp = self.questions[i]
                    y = self.reader(i,action)
                    require(type(y)==int and token(WORD.pack(y))==stamp and abs(x-y)==err,"payment")
                    boundary("first")
            boundary("paid")
            for i,_,flag,hit,cost in steps:
                changed = db.execute("UPDATE settlement SET hit=?,paid=?,loss=? WHERE position=? AND hit IS NULL",
                                     (hit,flag,cost,i))
                require(changed.rowcount==1,"concurrent confirmation")
                if i==base+4:
                    boundary("half")
        boundary("committed")
        return bits,"new"
