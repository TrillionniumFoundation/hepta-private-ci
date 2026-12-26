"""Training-only checks, development selection and digests for all six arms."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np

from compact import RIDGE, development, identity, moments, q24, score, solve
from construct import ORDER, arms, dictionary, fit_output
from evaluate_compact import locked
from optimizers import infer
from prefix import DOMAINS, HERE, require

FILES = ("CONSTRUCT_PLAN.md","construct.py","construct_fit.py","optimizers.py",
         "optimizers_lock.json","compact.py","evaluate_compact.py","prefix.py","sources.json")


def prepare(root,d):
    selected, data, dev = development(root,d)
    before = data.subset(data.teacher<2)
    prior = solve(moments(before.x,before.y,before.actions))
    require(identity(d,selected)==locked()[d]["manifest"],"profile")
    return selected,data,dev,prior


def collect(name,data,dev,prior):
    snaps, records, times = {}, {}, {}
    elapsed = 0
    begin = start = clock()
    for k,p in arms(name,data,prior):
        elapsed += clock()-start
        times[k] = elapsed
        snaps[k] = [z.copy() for z in p]
        records[k] = score(dev,infer(dev.x,p))
        start = clock()
    best = max(records,key=lambda t:records[t]["new"]+records[t]["old"])
    wall = clock()-begin
    return best,records,snaps,times,wall


def inspect(data,params,refit):
    x,y = data.x.astype(float),np.eye(data.actions)[data.y]
    w = params[0]
    prediction = x@w
    penalty = (w*w).sum()
    if len(params)==3:
        _,u,v = params
        value = np.maximum(x@u,0)
        if refit:
            fresh = fit_output(x,y,u)
            for p,q in zip(params,fresh,strict=True):
                require(np.max(np.abs(p-q)) < 1e-9 and np.array_equal(q24(p),q24(q)),
                        "readout replay")
        prediction += value@v
        penalty += (v*v).sum()
    return dict(objective=float(((prediction-y)**2).sum()+RIDGE*penalty)/2,
                correct=int(np.sum(infer(data.x,params)==data.y)))


def digest(params):
    return [sha256(v.tobytes()).hexdigest() for v in params]


def passes(value, target):
    return all(value[k]+.005>=target[k] for k in ("old","new"))


def train(root, folder):
    folder.mkdir(exist_ok=False)
    result = {"source":{k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}}
    old = locked()
    for d in DOMAINS:
        cols,data,dev,prior = prepare(root,d)
        row = dict(columns=cols, surviving=len(dictionary(data.x)[1]), rows=len(data.y), arms={})
        arrays = {}
        for name in ORDER:
            best,record,snap,_,_ = collect(name,data,dev,prior)
            train_stats, hashes = {},{}
            for k,p in snap.items():
                train_stats[k] = inspect(data,p,name in ("greedy","random","gaussian"))
                hashes[k] = digest(p)
                for j,w in enumerate(p):
                    label = f"{name}_{k}_{j}"
                    arrays[label] = w
                    if name == "full_bp" and k:
                        require(hashes[k][j] == old[d]["digest"][label], "prior BP changed")
            if name=="full_bp":
                require(best == old[d]["methods"]["full_bp"]["selected"],"prior selection")
            if name == "greedy":
                values = [v["objective"] for v in train_stats.values()]
                require(all(a >= b-1e-8 for a,b in zip(values,values[1:])), "monotonicity")
                for p in snap.values():
                    if len(p) == 1:
                        continue
                    u = p[1]
                    ij = [np.flatnonzero(s==1) for s in u.T]
                    binary = np.column_stack([data.x[:,a]*data.x[:,b] for a,b in ij])
                    require(np.array_equal(binary,np.maximum(data.x@u,0)),"hidden forward")
            row["arms"][name] = dict(selected=best,metrics=record,training=train_stats,digest=hashes)
        bp = row["arms"]["full_bp"]
        threshold = bp["metrics"][bp["selected"]]
        for name,r in row["arms"].items():
            r["first"] = next((k for k,v in r["metrics"].items() if passes(v,threshold)),None)
        np.savez(folder/(d+".npz"),**arrays)
        result[d] = row
    print(json.dumps(result, sort_keys=True, separators=(",",":")))


if __name__ == "__main__":
    train(*(Path(a) for a in sys.argv[1:]))
