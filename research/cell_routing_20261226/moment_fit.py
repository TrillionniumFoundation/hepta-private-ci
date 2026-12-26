"""Generate and fit 16 explicit directions per arm; only training and development features."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_info

from dialogue_data import load
from dialogue_fit import digest,inputs
from dialogue_model import select
from lexical_fit import clock
from moment import NAMES,check_base,choose,initial,evaluate,fold,joint,lift,standardize,unscaled
from prefix import HERE,require

LOCK = ("MOMENT_PLAN.md","moment.py","moment_fit.py","lexical_fit.py","lexical_fit1.json",
        "dialogue_inputs.json","dialogue_data.py","dialogue_model.py")


def fit(name,tx,y,sources,dx,target):
    scale,kind,activation = name.split("_")
    timing = {}
    start = clock()
    base,r = initial(tx,y,sources)
    mu = np.asarray(tx.sum(0)).ravel()/len(r)
    d = np.ones_like(mu) if scale=="raw" else 1/np.sqrt(np.maximum(mu*(1-mu),.01))
    timing["base"] = (clock()-start).tolist()
    check_base(base)
    u,info,used = choose(tx,r,mu,d,kind)
    timing["directions"] = used.tolist()
    start = clock()
    proj,linear = lift(mu,d,u,activation)
    raw = unscaled(tx,proj,linear,activation)
    h,mean,inv,corr = standardize(raw,linear)
    timing["lift"] = (clock()-start).tolist()
    if activation=="square" and kind=="spectral":
        require(np.max(np.abs(raw.T@r/len(r)-info["eigenvalues"]))<1e-8,"quadratic identity")
    start = clock()
    hd = (unscaled(dx,proj,linear,activation)-mean)*inv
    timing["dev_features"] = (clock()-start).tolist()
    start = clock()
    v = np.linalg.solve(h.T@h+4*np.eye(h.shape[1]),h.T@r)
    direct = fold(base,v,proj,inv,corr)
    timing["correction"] = (clock()-start).tolist()
    start = clock()
    scores = dx@base+hd@v
    direct_choice = select(target,scores)
    timing["dev_direct"] = (clock()-start).tolist()
    diff = float(np.max(np.abs(evaluate(dx,direct,activation)-scores)))
    require(diff<1e-9,"direct fold")
    trace,chosen,joint_steps = [],None,[]
    elapsed,valid = np.zeros(2,np.int64),np.zeros(2,np.int64)
    start = clock()
    for k,w,v in joint(tx,h,y):
        elapsed += clock()-start
        start = clock()
        s = dx@w+hd@v
        dev = select(target,s)
        if chosen is None or dev["numerator"]>chosen["numerator"]:
            best = fold(w,v,proj,inv,corr)
            chosen = dict(dev,step=k)
            retained = s
        valid += clock()-start
        trace.append(dict(dev,step=k))
        joint_steps.append(dict(step=k,train=elapsed.tolist(),valid=valid.tolist()))
        start = clock()
    diff_joint = float(np.max(np.abs(evaluate(dx,best,activation)-retained)))
    require(diff_joint<1e-9,"joint fold")
    timing["joint"] = joint_steps
    common = sum(np.asarray(timing[k]) for k in ("base","directions","lift","dev_features"))
    timing["standalone_direct"] = (common+timing["correction"]+timing["dev_direct"]).tolist()
    timing["standalone_joint"] = (common+elapsed+valid).tolist()
    # Include X-column reductions, X'y, Xw, residual projections and block multiplies.
    direct_cost = 2*16+4+(2 if activation=="square" else 1)
    if kind=="spectral":
        direct_cost += 1+2*info["operator_calls"]
    info.update(direct=direct_choice,joint=chosen,trace=trace,fold_error=[diff,diff_joint],
                params=dict(direct=digest(direct),joint=digest(best)),constant_features=int((inv==0).sum()),
                train_sparse_products=dict(direct=direct_cost,joint=direct_cost+2+128*2))
    return dict(projection=proj,wd=direct[0],vd=direct[2],wj=best[0],vj=best[2]),info,timing


def main(folder,archive,reverse):
    require(all(r["num_threads"]==1 for r in threadpool_info()),"single thread")
    t = clock()
    spec = inputs()
    train,dev = [load(folder,s,spec[s]) for s in ("train","dev")]
    tx,dx = train.wide.astype(float),dev.wide.astype(float)
    ty,dy = train.y.astype(float),dev.y.astype(float)
    names = NAMES[::-1] if reverse else NAMES
    report = dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in LOCK},
                  ns=dict(order=names,setup=(clock()-t).tolist(),arms={}),arms={})
    arrays = {}
    for name in names:
        print("starting",name,file=sys.stderr,flush=True)
        data,details,times = fit(name,tx,ty,train.source,dx,dy)
        arrays.update({name+"_"+key:v for key,v in data.items()})
        report["arms"][name] = details
        report["ns"]["arms"][name] = times
        print("done",name,details["joint"]["step"],times["standalone_joint"],file=sys.stderr,flush=True)
    np.savez(archive,**arrays)
    print(json.dumps(report,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),bool(int(sys.argv[3])))
