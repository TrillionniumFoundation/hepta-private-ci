"""Replay a locked graph using directed finite-precision messages."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ...corpus import load
from ...fit import stamp
from ...model import check
from ...scoring import metrics
from ..probes import CHUNK,design
from .fit import HERE,signatures
from .wire import predict


FAMILIES = ("random4","random8","random16","rings")
MAIN = ("exact","top16")
COMMON = ("numeric","synthetic","random16","rings","additive")


def replay(x,models,graphs):
    basis = models["local"],models["offset"]
    keys = sorted(graphs)
    theta = np.column_stack([models[k] for k in keys])
    scores = np.empty((len(x),len(keys)))
    discrepancy = np.zeros(len(keys))
    for t in range(0,len(x),CHUNK):
        block = x[t:t+CHUNK].astype(float)
        reference = np.clip(design(block,basis)@theta,0.,1.)
        local = block.reshape(-1,40,8).transpose(2,0,1).copy()@basis[0]+basis[1][:,None,:]
        q = np.column_stack([predict(block,local,models[k],graphs[k]["edges"]) for k in keys])
        scores[t:t+len(block)] = q
        discrepancy = np.maximum(discrepancy,np.abs(reference-q).max(axis=0))
    return {k:scores[:,j] for j,k in enumerate(keys)},{k:float(discrepancy[j]) for j,k in enumerate(keys)}


def comparisons(rows):
    names = {k:(*COMMON,"all","marginal","worst") for k in MAIN}
    names["exact"] += ("top16",)
    names.update(top4=("random4","additive","all"),top8=("random8","additive","all"))
    pairs = [(c,b) for c,values in names.items() for b in values]
    diffs = np.stack([rows[c]-rows[b] for c,b in pairs],axis=1)
    rng = np.random.default_rng(2412852)
    n = len(diffs)
    boot = np.empty((4000,len(pairs),2))
    for j in range(0,len(boot),32):
        sample = rng.integers(0,n,(32,n))
        mass = np.stack([np.bincount(v,minlength=n) for v in sample])
        boot[j:j+32] = (mass@diffs.reshape(n,-1)).reshape(32,len(pairs),2)/n
    result = {k:{} for k in names}
    for j,(c,b) in enumerate(pairs):
        result[c][b] = {tag:[float(diffs[:,j,i].mean()),*np.quantile(boot[:,j,i],[.025,.975]).tolist()]
                        for i,tag in enumerate(("brier","hit"))}
    return result


def decisions(results,errors):
    out = {}
    for c in MAIN:
        checks = dict(wire=errors[c]<1e-5)
        for name in COMMON+(("top16",) if c=="exact" else ()):
            value,_,upper = results[c][name]["brier"]
            checks[name] = value<=-.001 and upper<0
        out[c] = dict(checks=checks,passed=all(checks.values()))
    return out


def evaluate(repo,folder):
    frozen = json.loads((HERE/"frozen.json").read_text())
    folder = Path(folder)
    check(frozen["program"]==signatures(),"changed program")
    with np.load(folder/"models.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(frozen["stamp"]==stamp(models),"wrong fits")
    start = perf_counter()
    test = load(repo,"test")
    check(not np.intersect1d(test.histories,models["histories"]).size,"repeated dialogue")
    elapsed = dict(read=perf_counter()-start)
    start = perf_counter()
    q,errors = replay(test.x,models,frozen["graphs"])
    elapsed["replay_with_reference"] = perf_counter()-start
    rows,scores = {},{}
    start = perf_counter()
    for k,p in q.items():
        rows[k],scores[k] = metrics(test,p)
    for name in FAMILIES:
        ks = [k for k in rows if k.startswith(name+"_")]
        check(len(ks)==12,"controls")
        rows[name] = np.mean([rows[k] for k in ks],axis=0)
        scores[name] = {tag:np.mean([scores[k][tag] for k in ks],axis=0).tolist()
                        for tag in ("brier","hit","balanced","ties","halves")}
    paired = comparisons(rows)
    gates = decisions(paired,errors)
    elapsed["score"] = perf_counter()-start
    elapsed["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"test.json").write_text(json.dumps(elapsed,sort_keys=True,indent=1))
    return dict(stamp=frozen["stamp"],corpus=test.meta,scores=scores,max_error=errors,
                paired=paired,gates=gates)


if __name__=="__main__":
    print(json.dumps(evaluate(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
