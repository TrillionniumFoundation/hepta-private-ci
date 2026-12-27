"""Cover all five read locations, the shared-commit ambiguity and every scoring boundary."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from deferred_check import HERE
from scale_audit import check
from settle_chain import Chain,First
from settle_group import EXIT,Group
from settle_group_test import audit,commands,fixture,rejects
from settle_journal import POINT,Unresolved,prepare
from settle_journal_test import begin,die
from settle_payer_check import entries
from settle_store import READ


def apply(f,p,stop=""):
    with closing(Chain(f,p)) as owner:
        reader = First(p,owner.panel)
        with closing(Group(f,p,reader)) as scorer:
            bits,status = scorer.settle(0,commands(f,0),stop)
            check(bits==[0,1]*3+[1,0]*2 and not reader.queue)
            return owner.reads,owner.repairs,int(status=="new")


def retry(f,p,slot=0):
    with closing(Chain(f,p)) as owner:
        try:
            index = 10*slot
            rows = owner.panel(index,commands(f,slot)[0])
        except Unresolved:
            check(owner.reads==owner.repairs==0)
            return [0,0,0]
        check(len(rows)==5)
        for i,row in enumerate(rows):
            check(row[:4]==[p,2*i,commands(f,0)[2*i],10*i])
        return [owner.reads,owner.repairs,1]


def race(fn):
    with ThreadPoolExecutor(8) as pool:
        return [sum(v) for v in zip(*pool.map(lambda i:fn(),range(8)),strict=True)]


def interruption(path,point,j):
    f,p = begin(path)
    die([HERE/"settle_chain.py",f,p,commands(f,0)[0],point,str(j)],POINT[point])
    paid = len(entries(f,p))
    visible = (f/"physical").stat().st_size//READ.size
    check(paid==j+int(point=="reply") and visible==j+int(point not in ("armed","read")))
    repaired = point in ("appended","synced","inserted")
    unresolved = not repaired and paid!=5
    after = race(lambda:retry(f,p))
    if unresolved:
        check(after==[0,0,0] and audit(f,p,10,0,paid)[-1]==[1]*paid)
    else:
        check(after==[5-visible,int(repaired),8])
        check(apply(f,p)==(0,0,1) and apply(f,p)==(0,0,0))
        check(audit(f,p,10,10,5)[-1]==[10]*paid+[9]*(5-paid))
    return [visible,paid,*after,len(entries(f,p))]


def run(root):
    provider = {k:[interruption(root/f"{k}{j}",k,j) for j in range(5)] for k in POINT}
    group = {}
    for stage,code in EXIT.items():
        f,p = fixture(root/("score"+stage))
        prepare(f,p)
        die([HERE/"settle_chain_test.py",f,p,stage],code)
        count = len(entries(f,p))
        check(count==(0 if stage in ("reserved","intent") else 5))
        total = race(lambda:apply(f,p))
        check(total==[5-count,0,int(stage!="committed")])
        check(audit(f,p,10,10,5)[-1]==[1+int(stage in ("first","paid","half"))]*5)
        group[stage] = [count,*total]
    f,p = begin(root/"wrong")
    with closing(Chain(f,p)) as owner:
        row = commands(f,0)
        rejected = rejects(lambda:owner.panel(0,row[2]))+rejects(lambda:owner.panel(2,row[2]))
        rejected += rejects(lambda:retry(f,p,1))
        with closing(sqlite3.connect(f/"ledger")) as db:
            db.execute("UPDATE settlement SET action=action||'x' WHERE position=9")
            db.commit()
        rejected += rejects(lambda:retry(f,p))
    check(not entries(f,p) and (f/"physical").stat().st_size==0)
    for i,data in enumerate((b"abc",READ.pack(2,10),READ.pack(0,1),READ.pack(0,0)*2)):
        f,p = begin(root/f"partial{i}")
        die([HERE/"settle_chain.py",f,p,commands(f,0)[0],"armed","0"],101)
        with (f/"physical").open("ab") as file:
            file.write(data)
        if i:
            rejected += rejects(lambda:retry(f,p))
        else:
            check(retry(f,p)==[0,0,0])
        check(not entries(f,p))
    return dict(provider=provider,scorer=group,rejected=rejected,partial="unresolved",
                fields=["visible","committed","additional_reads","repairs","successful_retries","final_paid"])


if __name__=="__main__":
    os.umask(0o077)
    if len(sys.argv)>1:
        apply(Path(sys.argv[1]),sys.argv[2],sys.argv[3])
    else:
        with TemporaryDirectory(prefix="chain-") as folder:
            print(json.dumps(run(Path(folder)),sort_keys=True,indent=2))
