"""Build matched training inputs, price each held-pair replay and rotate final clocks."""
from pathlib import Path
from time import perf_counter_ns
import json
import os
import numpy as np
from threadpoolctl import threadpool_info
from .archive import need
from .fit import save
from .events import identity
from .model import clock
from .lexical import layout
from .lexical_run import read
from .stack import history,packets
from .pair import core,calibrate
from .nested import source
from .matched import ARMS,record,train,representation,project,trajectory,rollout


def packed(g,z,h,a,k,msg,ref):
    keep = {p:v for p,v in msg.items() if p//2!=g}
    (x,y,w),prep = clock(representation,z,h,a,k,keep)
    (other,rr,check),dual = clock(core,z,h,a,k,keep,project)
    need(check==ref and identity(*w[0],w[1])==identity(*other[0],other[1]),"previous representation")
    info = dict(input=identity(x,y),bytes=x.nbytes,rows=len(x),group=g,models={})
    return x,y,w,rr,info,dict(prep=prep,prior=dual,fits={},sweeps={})


def run(root):
    need(all(t["num_threads"]==1 for t in threadpool_info()),"thread count")
    old = json.loads((root/"previous_lock.json").read_bytes())
    ref = old["modes"]["previous"]
    labels = json.loads((root/"train"/"classes.local").read_bytes())
    k = len(labels)
    a,t = read(root,"train",labels,old["train"])
    z = layout(a,k,False)
    h = history(a["sizes"],a["y"],k)
    msg,_ = packets(z,h,k,range(8))
    out = dict(source=old["train"],folds=[],calibration={})
    times = dict(read=t,folds=[])
    curves = {name:[] for name in ARMS}
    held = []
    for g in range(4):
        x,y,w,rr,info,ns = packed(g,z,h,a,k,msg,ref["folds"][g])
        panel = [project(source(z,h,a,p,w)) for p in (2*g,2*g+1)]
        slim = ((None,w[0][1],w[0][2],None),w[1])
        stored = {}
        for name in ARMS:
            (model,steps),ns["fits"][name] = clock(train,x,y,name)
            summary = record(model,steps)
            if name=="ridge":
                delta = float(np.max(abs(model[0]-rr)))
                need(delta<1e-7,"central ridge")
                summary["error"] = delta
            start = perf_counter_ns()
            for d in panel:
                f,c,_ = trajectory(d,slim,model)
                curves[name].append((f,c))
                if name=="ridge":
                    for price in (0.,float.fromhex(ref["price"])):
                        base = rollout(d,slim,(rr,),price)
                        mixed = rollout(d,slim,model,price)
                        need(base["free"]==mixed["free"] and base["given"]==mixed["given"],"held predictions")
            ns["sweeps"][name] = perf_counter_ns()-start
            info["models"][name] = summary
            stored[name] = model
            print("outer",g,name,steps,flush=True)
        held.append((panel,slim,stored))
        out["folds"].append(info)
        times["folds"].append(ns)
        del x,y,w
    cal = perf_counter_ns()
    for name,curve in curves.items():
        price,target,n,m,digest = calibrate(curve,int((a["y"]==0).sum()))
        need(np.isfinite(price),"price")
        report = dict(limit=price.hex(),scores=target,n=n,ok=m,curve=digest)
        actual = np.zeros(4,np.int64)
        for panel,w,stored in held:
            for d in panel:
                r = rollout(d,w,stored[name],price)["free"]
                actual += [r[j] for j in ("complete","hits","false_call","correct")]
        need(actual.tolist()==target,"realized")
        out["calibration"][name] = report
        print(name,price,target,flush=True)
    times["plateau_check"] = perf_counter_ns()-cal
    del held
    x,y,w,rr,info,ns = packed(-1,z,h,a,k,msg,ref["final"])
    order = list(ARMS)
    ns["trials"] = []
    arrays = {}
    for rotation in (0,0,2,4):
        trial = []
        for name in order[rotation:]+order[:rotation]:
            (model,t),elapsed = clock(train,x,y,name)
            item = record(model,t)
            if name in info["models"]:
                need(info["models"][name]==item,"stable fit")
            else:
                info["models"][name] = item
                for j,v in enumerate(model):
                    arrays[name+"_"+str(j)] = v
            trial.append([name,elapsed])
            print(len(ns["trials"]),name,elapsed,flush=True)
        ns["trials"].append(trial)
    info["ridge_error"] = float(np.max(abs(arrays["ridge_0"]-rr)))
    need(info["ridge_error"]<1e-7,"final")
    out["final"] = info
    times["final"] = ns
    with (root/"matched.local.npz").open("xb") as f:
        np.savez(f,**arrays)
    save(root,"matched_lock.json",out)
    save(root,"matched_ns.json",times)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
