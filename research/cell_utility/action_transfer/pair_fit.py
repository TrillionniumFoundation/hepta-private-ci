"""Select a common price with a fixed held-pair false-call cap, using training only."""
import json
import os
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_info
from .archive import need
from .fit import save
from .model import clock
from .lexical import layout
from .lexical_run import read
from .nested import source,given,roll,threshold
from .frontier import trace
from .stack import history,packets
from .pair import check,core,calibrate


def filtered(a,k,project=None):
    use = a["shard"]>=2
    rows = np.repeat(use,a["sizes"])
    lengths = np.diff(a["ptr"])
    d = dict(sizes=a["sizes"][use],shard=a["shard"][use],y=a["y"][rows],
             indices=a["indices"][np.repeat(rows,lengths)],ptr=np.r_[0,np.cumsum(lengths[rows])])
    z = layout(d,k,False)
    h = history(d["sizes"],d["y"],k)
    msg,_ = packets(z,h,k,range(2,8))
    return core(z,h,d,k,msg,project)[-1]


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
    info = dict(train=lock["input"],first=sum(sizes),folds=[],negative=int((a["y"]==0).sum()))
    times = dict(first=local,read=t,fit=[],curves=[])
    curves = []
    held = []
    for g in range(4):
        kept = {p:v for p,v in msg.items() if p//2!=g}
        (w,r,summary),ns = clock(core,z,h,a,k,kept)
        times["fit"].append(ns)
        info["folds"].append(summary)
        if g==0:
            cold,times["cold"] = clock(filtered,a,k)
            need(cold["tag"]==summary["tag"] and cold["total_input"]==summary["total_input"],"cold")
            info["cold"] = cold["tag"]
        for p in (2*g,2*g+1):
            d = source(z,h,a,p,w)
            (f,values,meta),ns = clock(trace,d,w,r)
            curves.append((f,values))
            times["curves"].append(ns)
            held.append((d,((None,w[0][1],w[0][2],None),w[1]),r,given(d,w,r)))
        print("outer",g,len(kept),summary["tag"][:10],flush=True)
    _,_,info["final"] = core(z,h,a,k,msg)
    (cap,expected,n,feasible,digest),times["select"] = clock(calibrate,curves,info["negative"])
    need(np.isfinite(cap),"finite cap")
    y,sizes,c,v = (np.concatenate(rows) for rows in zip(*[
        (d["y"],d["sizes"],pred,margin) for d,w,r,(pred,margin) in held],strict=True))
    exact,num = threshold(y,c,v,sizes)
    need(len(y)==len(a["y"]) and len(sizes)==len(a["sizes"]),"partition")
    info.update(curve=digest,intervals=n,feasible=feasible,prices={})
    for name,price in (("capped",cap),("full",exact),("zero",0.)):
        targets = np.zeros(4,np.int64)
        for d,w,r,_ in held:
            g = roll(d,w,r,price)["free"]
            targets += [g[k] for k in ("complete","hits","false_call","correct")]
        if name=="capped":
            need(targets.tolist()==expected and 10*targets[2]<=info["negative"],"cap replay")
        if name=="full":
            need(num==targets[0],"oracle replay")
        info["prices"][name] = dict(limit=price.hex(),metrics=targets.tolist())
        print(name,price,targets)
    save(root,"pair_lock.json",info)
    save(root,"pair_ns.json",times)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
