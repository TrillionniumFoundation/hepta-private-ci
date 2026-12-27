"""Fit and price the log targets before opening any evaluation panel."""
from pathlib import Path
from time import perf_counter_ns as now
import os
import numpy as np
import json
from threadpoolctl import threadpool_info
from .archive import need
from .fit import save
from .events import identity
from .model import clock
from .lexical import layout
from .lexical_run import read
from .stack import history,packets
from .pair import calibrate
from .nested import source
from .matched import representation,record,train,project,trajectory,rollout
from .price_curves import lock,MATCHED
from .log_projection import central,aggregate,EPS


def benchmark(x,y,target,ref):
    methods = ["projected","ridge","plain83","skip83"]
    trials = []
    for n in (0,0,1,2,3):
        row = []
        for name in methods[n:]+methods[:n]:
            if name=="projected":
                r,elapsed = clock(central,x,y,EPS[name])
                need(identity(r)==target,"repeated projection")
            else:
                (model,t),elapsed = clock(train,x,y,name)
                need(record(model,t)==ref["models"][name],"repeated controls")
            row.append([name,elapsed])
            print("time",len(trials),name,elapsed,flush=True)
        trials.append(row)
    return trials


def run(root):
    need(all(t["num_threads"]==1 for t in threadpool_info()),"thread count")
    previous = lock(root,"matched",MATCHED)
    labels = json.loads((root/"train"/"classes.local").read_bytes())
    k = len(labels)
    a,t = read(root,"train",labels,previous["source"])
    z = layout(a,k,False)
    h = history(a["sizes"],a["y"],k)
    msg,_ = packets(z,h,k,range(8))
    frozen = dict(source=previous["source"],previous=MATCHED,eps=EPS,folds=[],calibration={})
    ns = dict(read=t,folds=[])
    curves = {name:[] for name in EPS}
    held = []
    for g in (0,1,2,3,-1):
        start = now()
        keep = {p:v for p,v in msg.items() if p//2!=g}
        x,y,w = representation(z,h,a,k,keep)
        shards = z[-1][np.isin(z[-1],list(keep))]
        ref = previous["folds"][g] if g>=0 else previous["final"]
        source_id = identity(x,y)
        need(source_id==ref["input"] and len(shards)==ref["rows"],"matched")
        info = dict(input=source_id,group=g,models={})
        elapsed = dict(representation_check=now()-start,fits={},sweep={})
        stored = {}
        if g>=0:
            panel = [project(source(z,h,a,p,w)) for p in (2*g,2*g+1)]
            slim = ((None,w[0][1],w[0][2],None),w[1])
        for name,eps in EPS.items():
            (model,check),elapsed["fits"][name] = clock(aggregate,x,y,shards,eps)
            stored[name] = model
            info["models"][name] = dict(weights=identity(model),check=check)
            if g>=0:
                start = now()
                for d in panel:
                    f,c,_ = trajectory(d,slim,(model,))
                    curves[name].append((f,c))
                elapsed["sweep"][name] = now()-start
            print("checked",g,name,check["delta"],flush=True)
        if g>=0:
            held.append((panel,slim,stored))
            frozen["folds"].append(info)
            ns["folds"].append(elapsed)
        else:
            r = central(x,y,EPS["projected"])
            info["central"] = identity(r)
            stored["central"] = r
            elapsed["times"] = benchmark(x,y,info["central"],ref)
            frozen["final"] = info
            ns["final"] = elapsed
            with (root/"log.local.npz").open("xb") as f:
                np.savez(f,**stored)
        del x,y,w
    start = now()
    for name,curve in curves.items():
        price,scores,n,m,digest = calibrate(curve,int((a["y"]==0).sum()))
        need(np.isfinite(price),"price")
        actual = np.zeros(4,np.int64)
        for panel,slim,stored in held:
            for d in panel:
                row = rollout(d,slim,(stored[name],),price)["free"]
                actual += [row[q] for q in ("complete","hits","false_call","correct")]
        need(actual.tolist()==scores,"realized")
        frozen["calibration"][name] = dict(limit=price.hex(),scores=scores,n=n,ok=m,curve=digest)
        print(name,price,scores,flush=True)
    ns["verify"] = now()-start
    save(root,"log_lock.json",frozen)
    save(root,"log_ns.json",ns)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
