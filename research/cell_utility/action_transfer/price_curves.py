"""Rebuild only the held-pair price curves from train. No test/dev input."""
from hashlib import sha256
import json
import os
from pathlib import Path
from time import perf_counter_ns
import numpy as np
from threadpoolctl import threadpool_info
from .archive import need
from .fit import save
from .events import identity
from .lexical import layout
from .lexical_run import read
from .stack import history,packets
from .matched_fit import packed
from .nested import source
from .matched import ARMS,record,train,project,trajectory,rollout
from .pair import calibrate

PREVIOUS = "c3a9cbc281caab578698d8c94be700902c7ee8ac8c3b3c7d968bd3fe57180749"
MATCHED = "352086f830c7f3c3609fbd78a94c50a98c4effe0dc1d5d441cccd208ae13f909"


def lock(root,name,pin):
    data = (root/(name+"_lock.json")).read_bytes()
    need(sha256(data).hexdigest()==pin,name)
    return json.loads(data)


def restore(root):
    start = perf_counter_ns()
    need(all(t["num_threads"]==1 for t in threadpool_info()),"BLAS")
    old = lock(root,"previous",PREVIOUS)
    ref = lock(root,"matched",MATCHED)
    labels = json.loads((root/"train"/"classes.local").read_bytes())
    k = len(labels)
    need(ref["source"]==old["train"],"train identity")
    a,_ = read(root,"train",labels,ref["source"])
    z = layout(a,k,False)
    h = history(a["sizes"],a["y"],k)
    msg,_ = packets(z,h,k,range(8))
    curves = {name:[] for name in ARMS}
    totals = {name:np.zeros(4,np.int64) for name in ARMS}
    ns = dict(setup=perf_counter_ns()-start,folds=[])
    for g in range(4):
        t = perf_counter_ns()
        prior = old["modes"]["previous"]["folds"][g]
        x,y,w,rr,info,_ = packed(g,z,h,a,k,msg,prior)
        panel = [project(source(z,h,a,p,w)) for p in (2*g,2*g+1)]
        slim = ((None,w[0][1],w[0][2],None),w[1])
        for name in ARMS:
            model,steps = train(x,y,name)
            r = info["models"][name] = record(model,steps)
            if name=="ridge":
                r["error"] = float(np.max(abs(model[0]-rr)))
            need(r==ref["folds"][g]["models"][name],"held weights")
            price = float.fromhex(ref["calibration"][name]["limit"])
            for d in panel:
                f,c,_ = trajectory(d,slim,model)
                curves[name].append((f,c))
                actual = rollout(d,slim,model,price)["free"]
                totals[name] += [actual[j] for j in ("complete","hits","false_call","correct")]
        need(info==ref["folds"][g],"held inputs")
        ns["folds"].append(perf_counter_ns()-t)
        print("verified",g,flush=True)
        del x,y,w
    neg = int((a["y"]==0).sum())
    out = {"counts":np.array([len(a["sizes"]),len(a["y"])-neg,neg],np.int64)}
    t = perf_counter_ns()
    for name,items in curves.items():
        target = ref["calibration"][name]
        price,scores,n,m,digest = calibrate(items,neg)
        need(dict(limit=price.hex(),scores=scores,n=n,ok=m,curve=digest)==target,"calibration")
        need(totals[name].tolist()==scores,"realized")
        x = np.unique(np.concatenate([f for f,_ in items]))
        y = sum(c[np.searchsorted(f,x,side="right")-1] for f,c in items)
        need(identity(x,y)==digest,"tally")
        out[name+"_x"] = x
        out[name+"_y"] = y
    ns["combine"] = perf_counter_ns()-t
    with (root/"curves.local.npz").open("xb") as fd:
        np.savez(fd,**out)
    ns["total"] = perf_counter_ns()-start
    save(root,"curves_ns.json",ns)


if __name__=="__main__":
    restore(Path(os.environ["ARUN"]))
