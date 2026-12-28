"""Held-out next-byte evaluation at the two frozen operating points."""
from collections import defaultdict
from hashlib import sha256
import json
from math import fsum,isfinite
from pathlib import Path
import sys
from time import perf_counter_ns
import numpy as np

from massive_panel import LANG,body,digest,require
from utf8_equal import prepare
from utf8_equal_trial import EQ
from utf8_parallel import panel,train_one
from utf8_route_bench import TEST
from utf8_route_live import evaluate as fixed
from utf8_suffix import Cell,JOINED,fingerprint,table
from utf8_switch_live import ALT,MAIN,evaluate,router
from utf8_switch_samples import samples

LABELS=("main","alt","base","noedge","fixed")
EPS=1e-8


def models(lib,a,b,old,folder):
    report=(folder/"utf8_equal_trial.json").read_bytes()
    require(sha256(report).hexdigest()==TEST,"model record")
    seq,data=prepare(lib,a,old)
    require(sha256(body(data)+b"\n").hexdigest()==EQ,"same bytes")
    reference=json.loads(report)["models"]
    cells=[]
    for j in JOINED:
        model,meta=train_one((lib,seq[j]))
        params=table(seq[j])
        require(dict(raw=meta,suffix=fingerprint(params))==reference[j],"model")
        cells.append(Cell(model,params))
    network=router(seq)
    raw,_,_=panel(a)
    panels=samples(a,b,sum(seq+raw[1:],[]))
    return cells,network,panels


def measure(rows):
    n=sum(row[0] for row in rows)
    total=fsum(r[1] for r in rows)
    pairs={}
    for j,name in enumerate(LABELS):
        d=[r[2][j][0]-r[1] for r in rows]
        visits=sum(r[2][j][1] for r in rows)
        require(len(rows)>0 and n<=visits<=10*n and all(map(isfinite,d)),"groups")
        pairs[name]=[visits/(10*n),fsum(d)/n,sum(z< -EPS for z in d),sum(z>EPS for z in d),max(d)]
    return dict(n=len(rows),bytes=n,full=total/n,extra=sum(r[3] for r in rows),pairs=pairs)


def scan(cells,network,part,items,out):
    ids,words,flags,classes=items
    isolated=(np.eye(10,dtype=bool),network[1])
    elapsed={}
    def timed(name,func):
        t=perf_counter_ns()
        r=[func(w) for w in words]
        elapsed[name]=perf_counter_ns()-t
        return r
    full=timed("full",lambda w:fixed(cells,w,False))
    main=timed("main",lambda w:evaluate(cells,w,network,MAIN))
    alt=timed("alt",lambda w:evaluate(cells,w,network,ALT))
    noedge=timed("noedge",lambda w:evaluate(cells,w,isolated,MAIN))
    two=timed("fixed",lambda w:fixed(cells,w,True))
    groups=defaultdict(list)
    rows=[]
    for i,(a,m,q,z,t) in enumerate(zip(full,main,alt,noedge,two,strict=True)):
        n=len(words[i].encode())
        require(a[2]==10*n and t[1]==a[1] and m.fallback==q.fallback==z.fallback,"identical")
        costs=[(m.switched,m.visits),(q.switched,q.visits),(m.base,m.visits-m.extra),
               (z.switched,z.visits),(t[0],t[2])]
        row=(n,a[0],costs,m.extra)
        rows.append(row)
        labels=["b"] if part=="b" else [LANG[i%10],"old" if i%10<4 else "new"]
        for g in labels:
            groups[g].append(row)
            if flags[i]:
                groups["clean/"+g].append(row)
    require(len(groups)==(2 if part=="b" else 24),"coverage")
    raw=body([flags,rows])
    if out:
        with (out/(part+".switch")).open("xb") as f:
            f.write(raw)
    report={g:measure(v) for g,v in groups.items()}
    fails={key:[g for g,r in report.items() if r["pairs"][key][0]>.5 or r["pairs"][key][1]>.02]
           for key in LABELS}
    return dict(ids=digest(ids),phrases=digest(words),rows=sha256(raw).hexdigest(),
                n=len(words),clean=sum(flags),classes=classes,overall=measure(rows),elapsed_ns=elapsed,
                groups=report,fails=fails)


def trial(lib,a,b,old,folder,out=None):
    cells,network,panels=models(lib,a,b,old,folder)
    result={}
    for part,items in panels.items():
        result[part]=scan(cells,network,part,items,out)
        print(part,result[part]["n"],result[part]["fails"]["main"],file=sys.stderr,flush=True)
    combined=[r["pairs"] for p in result.values() for r in p["groups"].values()]
    require(len(combined)==50,"groups")
    worst={k:[max(q[k][0] for q in combined),max(q[k][1] for q in combined),
              sum(q[k][0]>.5 or q[k][1]>.02 for q in combined)] for k in LABELS}
    return dict(reference=TEST,primary=vars(MAIN),secondary=vars(ALT),worst=worst,panels=result)


if __name__=="__main__":
    sys.stdout.buffer.write(body(trial(*map(Path,sys.argv[1:])))+b"\n")
