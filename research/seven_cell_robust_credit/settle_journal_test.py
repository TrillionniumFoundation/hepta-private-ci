"""Race eight re-opened owners against every interruption of one pending B read."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from deferred_check import HERE,wire
from scale_audit import check
from settle_group import EXIT,Group
from settle_group_test import audit,commands,fixture,rejects,state
from settle_journal import Owner,POINT,Unresolved,prepare
from settle_payer_check import entries
from settle_store import READ


def begin(root):
    f,p = fixture(root)
    prepare(f,p)
    def wrong(i,action):
        raise ValueError("defer")
    with closing(Group(f,p,wrong)) as g:
        try:
            g.settle(0,commands(f,0))
        except ValueError as exc:
            check(str(exc)=="defer")
        else:
            raise ValueError("incomplete reservation")
    check(audit(f,p,10,0,0)==[10,0,0,[]])
    return f,p


def consume(f,p,i,action,stop=""):
    with closing(Owner(f,p)) as owner:
        try:
            reply = owner.call(i,action,stop)
        except Unresolved:
            return ["unresolved",owner.reads,owner.repairs]
        check(reply[:3]==[p,i,action] and reply[3]==i*5)
        return ["supplied",owner.reads,owner.repairs]


def apply(f,p,stop=""):
    with closing(Owner(f,p)) as owner:
        with closing(Group(f,p,lambda i,s:owner.call(i,s)[3])) as scorer:
            bits,status = scorer.settle(0,commands(f,0),stop)
            check(bits==[0,1]*3+[1,0]*2)
            return [owner.reads,owner.repairs,int(status=="new")]


def die(args,code):
    result = subprocess.run([sys.executable,"-B","-S",*args],timeout=40,capture_output=True)
    check(result.returncode==code and result.stdout==result.stderr==b"")


def run(root):
    outcomes = {}
    for stop,code in POINT.items():
        f,p = begin(root/stop)
        row = commands(f,0)
        die([HERE/"settle_journal.py",f,p,"0",row[0],stop],code)
        before = len(entries(f,p))
        n = (f/"physical").stat().st_size
        check(before==int(stop=="reply") and n==8*int(stop not in ("read","armed")))
        with ThreadPoolExecutor(8) as pool:
            replies = list(pool.map(lambda j:consume(f,p,0,row[0]),range(8)))
        totals = [sum(v[i] for v in replies) for i in (1,2)]
        check(totals==[0,int(stop in ("appended","synced","inserted"))])
        if n:
            check(all(v[0]=="supplied" for v in replies))
            check(len(entries(f,p))==1 and entries(f,p)[0][-1]==8+before)
            check(apply(f,p)==[4,0,1])
            check(apply(f,p)==[0,0,0])
            check(audit(f,p,10,10,5)[-1]==[9+before,1,1,1,1])
        else:
            check(all(v[0]=="unresolved" for v in replies))
            check(consume(f,p,2,row[2])==["unresolved",0,0])
            check(audit(f,p,10,0,0)==[10,0,0,[]])
        outcomes[stop] = dict(visible_bytes=n,before=before,answer=replies[0][0],parallel=len(replies),
                              added_reads=totals[0],repairs=totals[1],final_paid=len(entries(f,p)))
    group = {}
    for stop,code in EXIT.items():
        f,p = fixture(root/("group"+stop))
        prepare(f,p)
        die([HERE/"settle_journal_test.py",f,p,stop],code)
        with ThreadPoolExecutor(8) as pool:
            finished = list(pool.map(lambda j:apply(f,p),range(8)))
        check(sum(v[-1] for v in finished)==int(stop!="committed"))
        group[stop] = dict(recovery=sum(v[0] for v in finished),final=audit(f,p,10,10,5))
    f,p = begin(root/"unknown")
    row = commands(f,0)
    failures = rejects(lambda:consume(f,p,0,row[1]))+rejects(lambda:consume(f,p,1,row[1]))
    failures += rejects(lambda:consume(f,p,10,commands(f,1)[0]))
    die([HERE/"settle_journal.py",f,p,"0",row[0],"armed"],101)
    with (f/"physical").open("ab") as file:
        file.write(b"abc")
    check(consume(f,p,0,row[0])==["unresolved",0,0] and not entries(f,p))
    for k,value in enumerate((READ.pack(2,10),READ.pack(0,1),READ.pack(0,0)*2)):
        f,p = begin(root/f"wrong{k}")
        die([HERE/"settle_journal.py",f,p,"0",commands(f,0)[0],"armed"],101)
        with (f/"physical").open("ab") as file:
            file.write(value)
        failures += rejects(lambda:consume(f,p,0,commands(f,0)[0]))
        check(not entries(f,p))
    return dict(provider=outcomes,scorer=group,rejected=failures,partial="unresolved")


if __name__=="__main__":
    os.umask(0o077)
    if len(sys.argv)>1:
        apply(Path(sys.argv[1]),sys.argv[2],sys.argv[3])
    else:
        with TemporaryDirectory(prefix="journal-") as d:
            print(json.dumps(run(Path(d)),sort_keys=True,indent=2))
