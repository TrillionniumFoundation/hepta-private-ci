"""Exercise the application ledger from the actual service results, offline."""
from collections import Counter
from contextlib import closing
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic_ns
from types import SimpleNamespace

from .ledger import db, initialize, state, deliver
from .source import project
from ..run import inputs, require, save
from ..restart.run import EDGE, SUCCESS, DIRECTIONS

HERE = Path(__file__).resolve().parent
CUTS = ("updated","inserted","committed")


def send(path,packets,exit_code=0):
    clients = []
    try:
        for packet in packets:
            worker = subprocess.Popen([sys.executable,"-I","-B",str(HERE/"ledger.py"),str(path)],
                text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
            clients.append(worker)
            print(json.dumps(packet),file=worker.stdin,flush=True)
        for worker in clients:
            require(worker.stdout.readline()=="ready\n","ready")
        for worker in clients:
            print("go",file=worker.stdin,flush=True)
        results = []
        for worker in clients:
            require(worker.wait(timeout=60)==exit_code,"child status")
            out = worker.stdout.read()
            if exit_code:
                require(not out,"no acknowledgement")
            else:
                results.append(json.loads(out))
        return results
    finally:
        for child in clients:
            if child.poll() is None:
                child.terminate()
                child.wait()
            child.stdin.close()
            child.stdout.close()


def check(path,x,ops):
    v,words,log = state(path)
    value = x
    require(v==len(log)==len(ops),"contiguous")
    for i,(operation,version) in enumerate(log):
        require(operation==ops[i] and operation["version"]==i==version-1 and
                operation["before"]==value.hex(),"history")
        value = bytes.fromhex(operation["after"])
    require(words==value,"stored model")
    return v


def cases(root,out,x,y):
    records = {}
    for point in (*SUCCESS,*EDGE):
        data = root/point/"service"
        ops,waiting = project(data,x,y)
        path = out/(point+".db")
        initialize(path,x)
        seen = Counter()
        with closing(db(path)) as handle:
            for _ in range(2):
                for k,op in enumerate(ops):
                    result,n = deliver(handle,DIRECTIONS[k],op)
                    require(n==k+1,"original version acknowledgement")
                    seen[result] += 1
        require(seen["applied"]==seen["duplicate"]==len(ops),"prefix")
        require(project(data,x,y)==(ops,waiting),"archive changed")
        records[point] = dict(version=check(path,x,ops),waiting=waiting,seen=seen)
    return records


def race(out,x,ops):
    trials = {}
    for mode in ("shared","distinct"):
        path = out/(mode+".db")
        initialize(path,x)
        trials[mode] = {}
        for i,key in enumerate(DIRECTIONS):
            packets = [[key if mode=="shared" else key+str(k),ops[i]] for k in range(8)]
            replies = send(path,packets)
            counts = Counter(tag for tag,n in replies)
            require(counts=={"applied":1,"duplicate" if mode=="shared" else "stale":7},"race")
            require(all(n==(None if tag=="stale" else i+1) for tag,n in replies),"reply")
            check(path,x,ops[:i+1])
            trials[mode][key] = counts
        with closing(db(path)) as c:
            require(deliver(c,"old-again",ops[0])==["stale",None],"same bytes different version")
        check(path,x,ops)
    return trials


def interrupt(out,x,ops):
    rows = {}
    for i,key in enumerate(DIRECTIONS):
        rows[key] = {}
        for cut in CUTS:
            path = out/(key+"-"+cut+".db")
            initialize(path,x)
            if i:
                with closing(db(path)) as c:
                    require(deliver(c,"forward",ops[0])==["applied",1],"prefix")
            send(path,[[key,ops[i],cut]],73)
            v = check(path,x,ops[:i+int(cut=="committed")])
            answer, = send(path,[[key,ops[i]]])
            require(answer==["duplicate" if cut=="committed" else "applied",i+1],"restart")
            rows[key][cut] = dict(reopened=v,reply=answer[0],final=check(path,x,ops[:i+1]))
    return rows


def exhaustive(out,x,ops):
    path = out/"model.db"
    initialize(path,x)
    counts = Counter()
    traces = Counter()
    # All four-message schedules on two names per direction, plus a conflicting
    # key and a second origin for the same version. Compare every prefix.
    actions = [("x",0,False),("y",0,False),("z",1,False),
               ("w",1,False),("x",1,False),("x",0,True)]
    with closing(db(path)) as c:
        for trace in product(actions,repeat=4):
            # The enumeration uses independent states and no concurrent readers.
            c.execute("DELETE FROM history")
            c.execute("UPDATE actor SET version=0,words=?",(x,))
            version,keys = 0,{}
            for name,i,alternate in trace:
                op = dict(ops[i])
                if alternate:
                    op["origin"] = "other"
                if name in keys:
                    prediction = ["duplicate",i+1] if keys[name]==(i,alternate) else ["conflict",None]
                elif i!=version:
                    prediction = ["stale",None]
                else:
                    keys[name] = (i,alternate)
                    version += 1
                    prediction = ["applied",version]
                observed = deliver(c,name,op)
                require(observed==prediction,"model discrepancy")
                counts[observed[0]] += 1
                v,w = c.execute("SELECT version,words FROM actor").fetchone()
                require(v==version and w==(x if v!=1 else bytes.fromhex(ops[0]["after"])),"state")
                log = c.execute("SELECT logical,new_version,payload FROM history").fetchall()
                require(len(log)==version==len(keys),"record count")
                for k,n,body in log:
                    j,other = keys[k]
                    wanted = dict(ops[j])
                    if other:
                        wanted["origin"] = "other"
                    require(n==j+1 and json.loads(body)==wanted,"record")
            traces[str(version)] += 1
    return dict(prefixes=counts,traces=traces)


def run(checkpoint,root,out):
    out.mkdir()
    x,y = inputs(SimpleNamespace(checkpoint=checkpoint))
    ops,waiting = project(root/"clean"/"service",x,y)
    require(not waiting and len(ops)==2,"complete control")
    summary,cost = {},{}
    for f in (cases,race,interrupt,exhaustive):
        t = monotonic_ns()
        record = f(root,out,x,y) if f==cases else f(out,x,ops)
        cost[f.__name__] = monotonic_ns()-t
        print(f.__name__,cost[f.__name__],flush=True)
        summary[f.__name__] = record
    save(out,"results.json",dict(summary,settlements=0,publications=0,live_models=0))
    save(out,"time.json",cost)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
