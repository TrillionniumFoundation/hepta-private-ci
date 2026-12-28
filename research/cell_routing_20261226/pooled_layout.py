"""Compare an algebraically equivalent compact solver on the frozen public inputs."""
from itertools import permutations
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

import numpy as np

from massive_data import checked
from massive_panel import body,digest,require
from pooled_compact import local,rebuild
from pooled_edit import fit
from pooled_replay import SOURCE,RESULT
from pooled_trial import SUPPORT,center,data,subset
from wide_edit import gradient,unit


def benchmark(train,x,params,cert):
    values={"compact":local,"dense":fit,"bp":gradient}
    orders=list(permutations(values))
    times={name:[] for name in values}
    for i in range(-3,30):
        for name in orders[i%6]:
            algo=values[name]
            arg=params["bp" if name=="bp" else "pooled"]
            t=perf_counter_ns()
            m=algo(*train,arg)
            t1=perf_counter_ns()
            a=m.act(x)
            t2=perf_counter_ns()
            require(t<t1<t2 and digest(a.tolist())==cert["bp" if name=="bp" else "pooled"],
                    "timed predictions")
            if i>=0:
                times[name].append([t1-t,t2-t])
            del m
    return dict(samples=times,medians={k:list(map(median,zip(*v,strict=True))) for k,v in times.items()})


def run(q,n,cfg,ref):
    k=len(q["p"])
    selected=subset(q["train"],k,n)
    require(digest(selected.tolist())==ref["support"],"members")
    raw,y=q["x"][selected],q["train"][selected]
    train,x=center(raw,y,q["p"],q["z"])
    params=cfg["pooled"]
    model=fit(*train,params)
    def validate(m,z,expected,label):
        delta=float(np.max(abs(m.weight-expected.weight)))
        require(delta<1.e-10 and np.array_equal(m.count,expected.count)
                and digest(m.act(z).tolist())==label,"readout")
        return delta
    full=ref["actions"]["pooled"]
    error=validate(local(*train,params),x,model,full)
    w=np.arange(len(y))%4
    def check(ids,pin,recenter):
        keep=np.isin(w,ids)
        start=perf_counter_ns()
        got,mu,blocks=rebuild(raw,y,q["p"],w,ids,params,None if recenter else raw.mean(0))
        elapsed=perf_counter_ns()-start
        basis=raw[keep].mean(0) if recenter else raw.mean(0)
        require(np.max(abs(mu-basis))<1.e-13,"cohort mean")
        rebuilt=fit(unit(raw[keep]-basis),y[keep],unit(q["p"]-basis),params)
        delta=validate(got,unit(q["z"]-mu),rebuilt,pin)
        return dict(error=delta,workers=ids,arrays=sum(b.payload_size() for b in blocks),
                    origin_upload=len(ids)*8*(1+len(mu)) if recenter else 0,
                    broadcast=len(ids)*8*len(mu) if recenter else 0,rebuild_ns=elapsed)
    joined=check([0,1,2,3],full,True)
    drops=[]
    for j,row in enumerate(ref["partitions"]["drops"]):
        ids=[i for i in range(4) if j!=i]
        drops.append([check(ids,row["fixed"],False),check(ids,row["rebuilt"],True)])
    return dict(shots=n,k=k,solve_size=min(384,k*(n-1)),max_compact_error=error,
        full=joined,removed=drops,dense_arrays=4*ref["partitions"]["one_block_bytes"],
        timing=benchmark(train,x[:256],cfg,ref["first"]))


def main(folder,doc):
    source=checked(folder/"pooled_source.json",SOURCE)
    old=checked(doc,RESULT)
    cases={}
    for tag in ("c","d"):
        q=data(folder,tag,source["data"][tag])
        for n in SUPPORT:
            key=tag+str(n)
            cases[key]=run(q,n,old["parameters"],old["cases"][key])
            print(key,cases[key]["timing"]["medians"],file=sys.stderr,flush=True)
    return dict(source=SOURCE,previous=RESULT,cases=cases)


if __name__=="__main__":
    sys.stdout.buffer.write(body(main(*map(Path,sys.argv[1:])))+b"\n")
