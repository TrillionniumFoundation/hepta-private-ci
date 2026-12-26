"""No action execution or authorization. Compare integer protection and domain gates."""
import json
from pathlib import Path
import sys
import time

import numpy as np

from prefix import DOMAINS
from ..score import decide,readout
from .fit import controls,require
from .integer import exact,gates,path
from .study import collect,evidence,paired,scores


def metrics(z,y,ids):
    s = scores(z,y)
    return np.stack([s[ids==k].mean(axis=0) for k in sorted(set(ids))])


def certificate(a,b):
    common = set(a)&set(b)
    decisions = sum(a[t][0]!=b[t][0] for t in common)
    logits = sum(a[t]!=b[t] for t in common)
    return dict(shared=len(common),opposite=decisions,distinct_logits=logits)


def run(archive,folder,binary):
    raw,p0,chunks,panels,early = collect(archive,folder)
    anchor = raw.astype(np.int64)
    cols = np.vstack([x for x,y,keys in [*panels.values(),*early.values()]])
    q = np.unique(cols,axis=0)
    t = time.perf_counter_ns()
    m,den = exact(anchor)
    prepared = time.perf_counter_ns()
    hard,state = path(anchor,p0,chunks,m,q)
    finished = time.perf_counter_ns()
    models,rank = controls(raw,p0,chunks)
    require(rank["free"]==m.shape[1],"null dimension")
    prev = json.loads(Path(__file__).with_name("results.json").read_bytes())
    rng = np.random.default_rng(24122673)
    summary,draws,old,new = {},{},{},{}
    timings = {}
    # Old and new sets compare final source and soft decisions at the same state.
    for name,(x,y,ids) in panels.items():
        masks = gates(x,name not in DOMAINS,anchor,m)
        parent = x@p0
        changes = x@models["soft"][-1]
        require(np.array_equal(readout(binary,[hard[-1].T.tolist()],x),x@hard[-1]),"deployment")
        arms = dict(source=parent,soft=changes,integer=x@hard[-1],rounded=x@models["hard"][-1])
        arms.update({k:np.where(flag[:,None],changes,parent) for k,flag in masks.items()})
        stats = {}
        ref = metrics(parent,y,ids)
        draw = draws.setdefault(len(ref),rng.integers(0,len(ref),(4000,len(ref))))
        for key,r in arms.items():
            u = metrics(r,y,ids)
            if key in ("source","soft"):
                require(evidence(u)==prev["holdout"][name]["runs"][key]["76"],"prior drift")
            brier = paired(u[:,0]-ref[:,0],draw)
            hit = paired(u[:,1]-ref[:,1],draw)
            passed = (brier["ci"][1]<=.005 and hit["mean"]>=-.005 if name in DOMAINS
                      else brier["ci"][1]<0 and hit["mean"]>=0)
            stats[key] = dict(evidence(u),brier_delta=brier,hit_delta=hit,
                changed_actions=int((decide(r)!=decide(parent)).sum()),
                changed_scores=int((r!=parent).any(axis=1).sum()),
                soft_routes=int(masks[key].sum()) if key in masks else None,passed=passed)
        summary[name] = dict(rows=len(x),tasks=len(ref),scores=stats)
        table,logits = (old,parent) if name in DOMAINS else (new,changes)
        for row,z,a in zip(x,logits,decide(logits),strict=True):
            table[row.tobytes()] = (int(a),int(z[0]),int(z[1]))

    union = set(old)&set(new)
    transitions = {k:sum(row.tobytes() in union for row in x) for k,(x,y,keys) in panels.items()}
    keys = {row.tobytes() for row in anchor}
    x = cols
    def predict(mode):
        if mode=="integer":
            return x@hard[-1]
        if mode=="span":
            mask = (x@m!=0).any(axis=1)
        if mode=="membership":
            mask = np.array([r.tobytes() not in keys for r in x])
        if mode=="known":
            mask = known
        return np.where(mask[:,None],x@models["soft"][-1],x@p0)
    known = np.concatenate([np.full(len(v[0]),d not in DOMAINS)
                            for d,v in [*panels.items(),*early.items()]])
    for mode in ("integer","known","span","membership"):
        ns = []
        for _ in range(8):
            start = time.perf_counter_ns()
            predict(mode)
            ns.append(time.perf_counter_ns()-start)
        timings[mode] = ns[1:]
    changes = (anchor@(hard[-1]-p0)!=0).any(axis=1)
    require(not changes.any(),"final old rows")
    return dict(summary=summary,checks={k:all(v["scores"][k]["passed"] for v in summary.values())
                for k in stats},matched=certificate(old,new),shared_occurrences=transitions,
                exact=dict(state,denominators=den,query_rows=len(q),rows=len(cols),
                    unique_anchors=len(keys),max_basis=int(abs(m).max())),
                ns=dict(basis=prepared-t,training_and_checks=finished-prepared,serving=timings))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
