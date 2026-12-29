"""All 92x8 plans and both conversion rules through both native images and a restart."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import threading

from carry_book import book, choose, read, reserve
from carry_host import Guard, MAX, Observer, digest, require, route
from carry_plans import ARRAY, METHODS, PLAN, PRIOR, encode, fingerprint, np, plans, raw

HERE = Path(__file__).resolve().parent
IMAGES = ("f16d5116b4ebcb9842f4c1ee8ee2504ace9bb51543a6dacb48d2fdcfa9ab0b6d",
          "e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d")
REPORT = "8c06d55fb9d1817d8376e0d3fc5dbc9efadc67296d3dcb5f053d5c0f12dae356"


def items(rows):
    for row in rows:
        for method in METHODS:
            ref = f'{row["policy"]}.{row["level"]}.{method}'
            yield ref, row["units"], tuple(tuple(c) for c in row[method])


def target(ref):
    i,j,_ = ref.split(".")
    return (int(i)+int(j))%4


def refused(label, op, *args):
    try:
        op(*args)
    except ValueError as err:
        require(str(err) == label, ("wrong rejection",str(err),label))
        return
    raise ValueError("unexpected acceptance "+label)


def oracle(n,p):
    carry = n-sum(p[0])
    return [[n,*p[0],carry], *[[carry,*v,carry-sum(v)] for v in p[1:]]]


def archive(previous, source):
    rows, rep = plans(previous,source)
    stored = json.loads(raw(HERE/"carry_archive.json",REPORT).read_bytes())
    require(stored["rows"] == fingerprint(rows) and stored["repairs"] == fingerprint(rep)
            and digest(HERE/"carry_plans.py") == stored["script"] and stored["plan"] == PLAN, "other host")
    return rows


def start(dbpath, fn, rows):
    require(not dbpath.exists(), "fresh database")
    seen = Observer(fn)
    with book(dbpath) as db:
        for ref, n, p in items(rows):
            first = reserve(db,seen,ref,n,p)
            require(reserve(db,seen,ref,n,p) == first, "early replay")
            require(read(db,ref) == (p,first,None,None), "pre-disclosure")
        require(len(seen.events) == 1472, "no duplicate")
        require(db.execute("SELECT count(*) FROM picks WHERE choice IS NOT NULL").fetchone()[0] == 0,
                "premature decision")
    print(encode({"first":fingerprint(seen.events),"count":len(seen.events)}))


def second(dbpath, fn, rows, early_data):
    full = []
    actual = []
    changes = []
    seen = Observer(fn)
    choices = [0]*4
    with book(dbpath) as db:
        for ref,n,p in items(rows):
            keyref = ref.split(".")[-1]
            events = oracle(n,p)
            saved, parent, chosen, child = read(db,ref)
            require(saved == p and parent.returned == events[0][-1] and chosen is None
                    and child is None, "restart")
            require(reserve(db, seen, ref,n,p) == parent, "early replay")
            j = target(ref)
            charges = p[1+j]
            choices[j] += 1
            wrong = (n+1 if n < MAX else n-1)
            zero = ((0,0,0,0),)*5
            refused("reference already bound",reserve,db,seen,ref,wrong,zero)
            refused("missing",choose,db,seen,"absent",j,charges)
            amount = parent.returned
            bad = (amount,1,0,0)
            refused("over budget",choose,db,seen,ref,j,bad)
            refused("parent conservation",choose,db,lambda *_: -1,ref,j,charges)
            require(read(db,ref) == (saved,parent,None,None), "rollback")
            result = choose(db,seen,ref,j,charges)
            require(choose(db,seen,ref,j,charges) == result, "late replay")
            other = (j+1)%4
            refused("already assigned",choose,db,seen,ref,other,p[1+other])
            require(result.returned == events[j+1][-1] and result.units == amount, "selected")
            actual.append([ref,events[0],j,events[j+1]])
            require(seen.events[-1] == events[j+1], "observed budget")
            trace = Observer(fn)
            route(trace,n,p[0],p[1:])
            require(trace.events == events, "all alternatives")
            full.append([ref,trace.events])
            if keyref == "baseline":
                a = full[-2][1]
                changes.append([x[-1]-y[-1] for x,y in zip(a,events,strict=True)])
    require(early_data == {"first":fingerprint([a[1] for a in actual]), "count":1472},
            "before restart")
    require(seen.events == [a[-1] for a in actual] and choices == [368]*4, "selected events")
    with book(dbpath) as db:
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite")
        require(db.execute("SELECT count(*) FROM picks").fetchone() == (1472,), "rows")
        for ref,n,p in items(rows):
            saved, parent, chosen, child = read(db,ref)
            require((saved,parent.units,chosen) == (p,n,target(ref))
                    and sum(p[0])+sum(p[chosen+1])+child.returned == n, "durable")
    def sign(values):
        return {"larger":sum(a>0 for a in values),"equal":values.count(0),
                "smaller":sum(a<0 for a in values),"min":min(values),"max":max(values)}
    return {"first":early_data,"choices":choices, "selected":fingerprint(actual),
            "selected_returns":sign([x[-1][-1] for x in actual]),
            "full":fingerprint(full),"contingencies":4*len(full),
            "first_minus_original":sign([x[1][0][5]-x[1][0][0] for x in full]),
            "floor_minus_baseline_first":sign([x[0] for x in changes]),
            "floor_minus_baseline_late":sign([a for x in changes for a in x[1:]]),
            "post_restart_rows":len(actual),"checks_per_plan":["mismatched plan","missing",
                "over budget","wrong return rollback","late conflict","late retry","early retry"]}


def race_and_exit(path,fn):
    p = ((7,0,0,0),(2,0,0,0),(0,3,0,0),(0,0,4,0),(0,0,0,5))
    with book(path) as db:
        for i in range(33):
            reserve(db,fn,str(i),24,p)
        for illegal in (True, -1, 4, "1", 1.0):
            refused("choice",choose,db,fn,"0",illegal,p[1])
        refused("not the frozen debit",choose,db,fn,"0",0,p[2])
        refused("u32 vector",choose,db,fn,"0",0,(True,0,0,0))
        require(read(db,"0")[2] is None, "controls")
    # A write reached SQLite and the child exits without a commit.
    script = """import os,sqlite3,sys
db=sqlite3.connect(sys.argv[1])
db.execute("BEGIN IMMEDIATE")
c=db.execute("UPDATE picks SET choice=1,balance=14 WHERE ref='0' AND choice IS NULL")
if c.rowcount!=1: raise ValueError("setup")
os._exit(77)
"""
    run = subprocess.run([sys.executable,"-ISB","-c",script,str(path)], check=False)
    require(run.returncode == 77, "interruption")
    with book(path) as db:
        require(read(db,"0")[2:] == (None,None), "uncommitted change")
        require(choose(db,fn,"0",0,p[1]).returned == 15, "recover")
    barrier = threading.Barrier(2,timeout=20)
    def compete(ref,j):
        with book(path) as db:
            barrier.wait()
            try:
                return j,choose(db,fn,str(ref),j,p[1+j]).returned
            except ValueError as exc:
                require(str(exc) == "already assigned", "conflict type")
                return None
    with ThreadPoolExecutor(max_workers=2) as workers:
        for ref in range(1,33):
            pair = [workers.submit(compete,ref,j) for j in (0,1)]
            wins = [a for a in (task.result() for task in pair) if a is not None]
            require(len(wins) == 1, "one winner")
            with book(path) as db:
                _,_,j,child = read(db,str(ref))
                require(wins == [(j,child.returned)], "stored winner")
    return {"races":32,"single_winner":32,"precommit_exit_recovered":1,"controls":7}


def run(prior, source, obj, retained, output):
    output.mkdir(mode=0o700)
    rows = archive(prior,source)
    screens = []
    for i,path in enumerate((obj,retained)):
        dbpath = output/(str(i)+".db")
        fn = Guard(path,IMAGES[i])
        first = subprocess.check_output([sys.executable,"-B",str(HERE/"carry_screen.py"),
                                         "reserve",str(prior),str(source),str(path),str(i),str(dbpath)])
        data = second(dbpath,fn,rows,json.loads(first))
        data["race"] = race_and_exit(output/("race"+str(i)+".db"),fn)
        screens.append(data)
    require(screens[0] == screens[1], "both images")
    result = {"per_image":screens[0],"np":np.__version__,"python":sys.version.split()[0],
              "sqlite":sqlite3.sqlite_version,"images":IMAGES,"plan":PLAN,"prior":PRIOR,
              "archive":ARRAY,"full_comparison":REPORT,"trajectories":False, "settlement":False,
              "scripts":{n:digest(HERE/n) for n in ("carry_plans.py","carry_host.py",
                                                     "carry_book.py","carry_screen.py")}}
    (output/"carry_screen.json").write_text(encode(result)+"\n")


if __name__ == "__main__":
    if sys.argv[1] == "reserve":
        _, _, prior, source, image, which, db = sys.argv
        start(Path(db),Guard(Path(image),IMAGES[int(which)]),archive(Path(prior),Path(source)))
    else:
        run(*map(Path,sys.argv[1:]))
