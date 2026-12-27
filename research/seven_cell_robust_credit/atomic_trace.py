"""Replay the B questions in isolation with unchanged paid observation service."""
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns as now,process_time_ns as cpu

from atomic_abstain import AtomicAbstain
from cache_tasks import require
from deferred_check import HERE,wire
from meter_peer import fresh
from meter_reader import active,client,validate
from settle_group import Group
from settle_store import token

ARMS = ("base","atomic","wal","both")
YEARS = range(2013,2025)
COLUMNS = ("paid","score","local_cpu","store_commits","store_ns","payment_ipc","payment_commits",
           "payment_sync","payment_total","other_score")


def order(year):
    return [ARMS[(year-2013+k)%4] for k in (0,1,3,2)]


def reference():
    rows = []
    for part in ("early","late"):
        rows.extend(json.loads((HERE/f"meter_b_{part}.json").read_bytes()))
    require([r["meter"]["year"] for r in rows]==list(YEARS),"reference")
    return {y:row["result"] for y,row in zip(YEARS,rows,strict=True)}


class TimedDB:
    def __init__(self,db):
        self.db = db
        self.commits = []

    def commit(self):
        t = now()
        self.db.commit()
        self.commits.append(now()-t)

    def __getattr__(self,key):
        return getattr(self.db,key)


def mode(db,wal):
    if wal:
        require(db.execute("PRAGMA journal_mode=WAL").fetchone()==("wal",),"switch")
    require(db.execute("PRAGMA journal_mode").fetchone()==("wal" if wal else "delete",),"journal")
    require(db.execute("PRAGMA synchronous").fetchone()==(2,),"FULL")


def measure(home,y,variant,expected):
    root = home/variant/"B"/f"fremont{y}"
    folder = root/"B"
    pin = json.loads((root/"assignment").read_bytes())["pins"]["B"]
    require(not any((folder/k).exists() for k in ("payments_ns","invocations","begun")),"fresh")
    with (folder/"begun").open("xb") as f:
        f.write(wire([y,variant]))
    start = now()
    fast = variant in ("atomic","both")
    wal = variant in ("wal","both")
    kind = AtomicAbstain if fast else Group
    receipts,waits,times = [],[],[]
    with closing(kind(folder,pin,lambda *_: None)) as group:
        mode(group.db,wal)
        group.db = TimedDB(group.db)
        with TemporaryDirectory(dir="/tmp",prefix="read-") as tmp:
            with active(folder,pin,str(Path(tmp)/"pay")) as address:
                group.reader = client(address,pin,waits)
                opened = now()
                for i,(paid,_,_) in enumerate(expected["cases"]):
                    actions = [group.questions[j][0]+("read" if paid and j%2==0 else "abstain")
                               for j in range(10*i,10*i+10)]
                    group.db.commits.clear()
                    t,c = now(),cpu()
                    bits,status = group.settle(i,actions)
                    dt,dc = now()-t,cpu()-c
                    require(status=="new" and not group.reader.queue,"new complete panel")
                    require(len(group.db.commits)==(1 if fast and not paid else 2),"phase count")
                    times.append([paid,dt,dc,len(group.db.commits),sum(group.db.commits),waits[i][0]])
                    receipts.append((actions,bits))
                end = now()
        settled = group.db.execute("SELECT * FROM settlement ORDER BY position").fetchall()
        require(len(settled)==80 and all(r[2] is not None for r in settled),"complete")
        require([80,*[sum(r[i] for r in settled) for i in (2,3,4)]]==expected["counts"]["B"],"B costs")
    closed = now()
    # Cold read using the old class. It must see every complete panel without a new call.
    def deny(*_):
        raise RuntimeError("new debit on replay")
    with closing(Group(folder,pin,deny)) as reader:
        for i,(actions,bits) in enumerate(receipts):
            require(reader.settle(i,actions)==(bits,"cached"),"cold reader")
    cold = now()
    with closing(sqlite3.connect((folder/"debits").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        require(db.execute("SELECT * FROM permission").fetchall()==[],"unconsumed permission")
        paid_rows = db.execute("SELECT * FROM response ORDER BY position").fetchall()
    require(len(paid_rows)==expected["counts"]["B"][2] and
            len(paid_rows)*8==(folder/"physical").stat().st_size,"debits")
    events = validate(folder,waits,[v for row in times for v in (row[1],0)])
    lookup = {e["panel"]:e for e in events}
    require(5*len(lookup)==len(paid_rows),"payment panels")
    for i,row in enumerate(times):
        e = lookup.get(i)
        require(bool(e)==bool(row[0]),"owner called")
        terms = [sum(x[0] for x in e["measures"][k]) if e else 0 for k in ("commit","sync")]
        row.extend([*terms,e["wall"] if e else 0,row[1]-row[4]-row[5]])
        require(min(row)>=0 and row[6]+row[7]<=row[8]<=row[5],"nested measures")
    proof = token(wire([settled,receipts,paid_rows,token((folder/"physical").read_bytes())]))
    return dict(year=y,arm=variant,digest=proof,panels=times,
                clock=[opened-start,end-opened,closed-end,cold-closed])


def verify(rows):
    wanted = [(y,k) for y in YEARS for k in order(y)]
    require([(v["year"],v["arm"]) for v in rows]==wanted,"sequence")
    edges = Counter((u,v) for y in YEARS for u,v in zip(order(y),order(y)[1:]))
    require(len(edges)==12 and set(edges.values())=={3},"carryover balance")
    baseline = reference()
    for y in YEARS:
        require(len({r["digest"] for r in rows if r["year"]==y})==1,"action parity")
    stats = {}
    for name in ARMS:
        blocks = [v for v in rows if v["arm"]==name]
        entries = [entry for v in blocks for entry in v["panels"]]
        require(len(entries)==96 and [e[0] for e in entries]==
                [c[0] for y in YEARS for c in baseline[y]["cases"]],"coverage")
        expected = 135 if name in ("atomic","both") else 192
        require(sum(e[3] for e in entries)==expected,"commit total")
        for v in blocks:
            require(len(v["panels"])==8 and len(v["clock"])==4,"measurements")
            require(all(type(x)==int and x>=0 for x in v["clock"]),"windows")
            require(sum(r[1] for r in v["panels"])<=v["clock"][1],"time")
            for e in v["panels"]:
                require(len(e)==len(COLUMNS) and all(type(x)==int and x>=0 for x in e),"row")
                require(e[1]==e[4]+e[5]+e[9] and e[6]+e[7]<=e[8]<=e[5],"decomposition")
                require(e[3]==(1 if name in ("atomic","both") and not e[0] else 2),"commits")
        stats[name] = dict(by_payment=[[sum(e[j] for e in entries if e[0]==i) for j in range(len(COLUMNS))]
                                        for i in (0,1)],
                           phases=list(map(sum,zip(*(v["clock"] for v in blocks),strict=True))),
                           score=sum(e[1] for e in entries),worst=max(e[1] for e in entries),
                           year_score=[sum(e[1] for e in v["panels"]) for v in blocks])
    return stats


def run(raw,native,work):
    work.mkdir(mode=0o700)
    for key in ARMS:
        fresh(work/key,"B",raw,native)
    ref = reference()
    rows = []
    for year in YEARS:
        for variant in order(year):
            row = measure(work,year,variant,ref[year])
            with (work/f"{year}-{variant}.json").open("xb") as fp:
                fp.write(wire(row))
            rows.append(row)
    return dict(arms=ARMS,columns=COLUMNS,clock=["open","loop","close","cold"],
                rows=rows,stats=verify(rows))


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1]=="check":
        for name in sys.argv[2:]:
            result = json.loads(Path(name).read_bytes())
            require(verify(result["rows"])==result["stats"],"summary")
        print("matched")
    else:
        sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
