"""Reuse the same process-exit suite in DELETE and WAL modes. Reopen with the old reader."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from atomic_abstain import AtomicAbstain as Quiet,CRASH
from atomic_trace import mode
from cache_tasks import Task,require
from settle_chain import Chain,First
from settle_group import Group,EXIT
from settle_journal import prepare
from settle_payer import initialise
from settle_store import install,token


class AtomicAbstain(Quiet):
    def __init__(self,*args):
        super().__init__(*args)
        mode(self.db,wal)


def create(root):
    rows = []
    for i in range(8):
        tasks = [Task(f"slot-{i}-{j}",30,30+e) for j,e in enumerate([0,19,20,21,99])]
        rows.append([None]*3+tasks+[None])
    install(root,"zero-read",rows,"B")
    folder = root/"B"
    pin = token((folder/"questions").read_bytes())
    initialise(folder,pin)
    prepare(folder,pin)
    return folder,pin


def forbid(*args):
    raise RuntimeError("unexpected payment")


def forms(store,slot=0,paid=False):
    return [store.questions[i][0]+("read" if paid and i%2==0 else "abstain")
            for i in range(10*slot,10*slot+10)]


def issues(folder):
    with closing(sqlite3.connect((folder/"debits").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        return [(folder/"physical").stat().st_size,
                db.execute("SELECT count(*) FROM response").fetchone()[0],
                db.execute("SELECT count(*) FROM permission").fetchone()[0]]


def status(store):
    return store.db.execute("SELECT count(*),count(hit),coalesce(sum(paid),0) FROM settlement").fetchone()


def reject(op):
    try:
        op()
    except ValueError:
        return
    raise AssertionError("accepted conflicting operation")


def crash(folder,pin,old,point):
    result = subprocess.run([sys.executable,"-B","-S",Path(__file__).resolve(),"exit",
                             folder,pin,str(int(old)),point,str(int(wal))],timeout=20,capture_output=True)
    require(result.returncode==(EXIT if old else CRASH)["intent" if point=="intent_paid" else point],"wrong crash boundary")


def replay(root):
    counts = []
    for old in (False,True):
        for point in CRASH:
            folder,pin = create(root/(str(int(old))+point))
            if old:
                crash(folder,pin,True,"intent")
            crash(folder,pin,False,point)
            with closing(AtomicAbstain(folder,pin,forbid)) as s:
                require(s.db.execute("PRAGMA synchronous").fetchone()==(2,),"sync")
                first = status(s)
                visible = point=="visible"
                require(first==((10,10,0) if visible else ((10,0,0) if old else (0,0,0))),"partial result")
                if old or visible:
                    reject(lambda:s.settle(0,forms(s,paid=True)))
                bits,outcome = s.settle(0,forms(s))
                require(bits==[1,1,1,1,1,1,0,0,0,0],"price tie")
                require(outcome==("cached" if visible else "new"),"first reply")
                require(s.settle(0,forms(s))==(bits,"cached") and status(s)==(10,10,0),"duplicate")
                require(s.db.execute("SELECT sum(loss) FROM settlement").fetchone()==(318,),"cost")
                reject(lambda:s.settle(0,forms(s,paid=True)))
                reject(lambda:s.settle(2,forms(s,2)))
                reject(lambda:s.settle(True,forms(s,1)))
                reject(lambda:s.settle(1,list(reversed(forms(s,1)))))
                reject(lambda:s.settle(1,forms(s,1)[:-1]))
                require(status(s)==(10,10,0) and issues(folder)==[0,0,0],"unexpected debit")
            with closing(Group(folder,pin,forbid)) as original:
                require(original.settle(0,forms(original))==(bits,"cached"),"old reader")
            counts.append([old,point,*first,outcome])
    # A durable paid intent cannot be replaced by a quiet retry.
    folder,pin = create(root/"paid")
    crash(folder,pin,True,"intent_paid")
    with closing(Chain(folder,pin)) as owner:
        reader = First(pin,owner.panel)
        with closing(AtomicAbstain(folder,pin,reader)) as s:
            require(status(s)==(10,0,0),"missing intent")
            reject(lambda:s.settle(0,forms(s)))
            require(issues(folder)==[0,0,0],"debit on rejection")
            paid = forms(s,paid=True)
            actual,label = s.settle(0,paid)
            require(label=="new" and status(s)==(10,10,5),"paid fallback")
            require(issues(folder)==[40,5,0] and owner.reads==5,"paid exactly once")
            require(s.settle(0,paid)==(actual,"cached"),"paid replay")
            reject(lambda:s.settle(0,forms(s)))
            require(s.settle(1,forms(s,1))[1]=="new","next abstain")
            require(status(s)==(20,20,5) and issues(folder)==[40,5,0] and owner.reads==5,"read budget")
    return dict(recovery=counts,abstention_debits=0,paid_reads=5,pending_grants=0,paid_entries=5,
                paid_bytes=40,scope="process exit and durable SQLite reopen")


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1:]:
        op,folder,pin,old,point,choice = sys.argv[1:]
        wal = bool(int(choice))
        require(op=="exit","test only")
        with closing((Group if int(old) else AtomicAbstain)(Path(folder),pin,forbid)) as s:
            s.settle(0,forms(s,paid=point=="intent_paid"),"intent" if point=="intent_paid" else point)
        raise RuntimeError("fault did not fire")
    results = {}
    for wal in (False,True):
        with TemporaryDirectory() as temp:
            results["wal" if wal else "delete"] = replay(Path(temp))
    require(results["wal"]==results["delete"],"journal divergence")
    print(json.dumps(results,indent=2,sort_keys=True))
