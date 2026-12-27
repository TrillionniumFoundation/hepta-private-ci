"""Freeze four context ablations using only the original training split."""
from functools import partial
import json
import os
from pathlib import Path
from time import perf_counter_ns
import numpy as np
from threadpoolctl import threadpool_info
from .archive import need
from .fit import save
from .model import clock
from .lexical import layout
from .lexical_run import read
from .nested import source,roll
from .frontier import trace
from .stack import history,packets
from .pair import check,core,calibrate
from .pair_fit import filtered
from .previous import add_context,MODES


def select(a,z,h,k,msg,variant):
    project = partial(add_context,variant=variant)
    info = dict(folds=[],held=[])
    cost = dict(fit=[],curves=[])
    curves,panel = [],[]
    for g in range(4):
        training = {p:v for p,v in msg.items() if p//2!=g}
        (w,r,s),elapsed = clock(core,z,h,a,k,training,project)
        info["folds"].append(s)
        cost["fit"].append(elapsed)
        if g==0:
            cold,cost["cold"] = clock(filtered,a,k,project)
            need(cold["tag"]==s["tag"],"cold")
            info["cold"] = cold["tag"]
        for p in (2*g,2*g+1):
            d = project(source(z,h,a,p,w))
            (f,c,meta),dt = clock(trace,d,w,r)
            curves.append((f,c))
            info["held"].append(meta)
            cost["curves"].append(dt)
            panel.append((d,((None,w[0][1],w[0][2],None),w[1]),r))
        print(variant,g,flush=True)
    neg = int((a["y"]==0).sum())
    price,metrics,n,ok,digest = calibrate(curves,neg)
    need(np.isfinite(price),"price")
    at = perf_counter_ns()
    counts = np.zeros(4,np.int64)
    for d,w,r in panel:
        free = roll(d,w,r,price)["free"]
        counts += [free[j] for j in ("complete","hits","false_call","correct")]
    cost["verify"] = perf_counter_ns()-at
    need(counts.tolist()==metrics,"replay")
    (w,r,final),cost["final"] = clock(core,z,h,a,k,msg,project)
    info.update(width=len(r),final=final,curve=digest,price=price.hex(),counts=metrics,negatives=neg,
                intervals=n,feasible=ok)
    print(variant,len(r),price,metrics,flush=True)
    return info,cost


def run(root):
    labels = json.loads((root/"train"/"classes.local").read_bytes())
    need(all(v["num_threads"]==1 for v in threadpool_info()),"threads")
    lock = json.loads((root/"train"/"lock.json").read_bytes())
    k = len(labels)
    a,t = read(root,"train",labels,lock["input"])
    z = layout(a,k,False)
    h = history(a["sizes"],a["y"],k)
    (msg,sizes),local = clock(packets,z,h,k,range(8))
    check(z,h,k,msg)
    info = dict(train=lock["input"],first=sum(sizes),primary=MODES[0],modes={})
    times = dict(read=t,first=local,modes={})
    for name in MODES:
        info["modes"][name],times["modes"][name] = select(a,z,h,k,msg,name)
    save(root,"previous_lock.json",info)
    save(root,"previous_ns.json",times)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
