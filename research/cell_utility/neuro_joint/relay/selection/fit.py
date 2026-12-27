"""Independently fitted ring candidates. No test corpus is read here."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from prefix import root
from ..corpus import load
from ..fit import fit, signature as base_signature, stamp
from ..graph import BASE, labels, ring
from ..model import BYTES, check
from ..scoring import predict


SEEDS = (2412823,2412824,2412825)
LAYOUTS = ("stride","shuffle")
HERE = Path(__file__).parent


def signatures():
    base = base_signature()
    base["scoring.py"] = sha256((HERE.parent/"scoring.py").read_bytes()).hexdigest()
    base["selection"] = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in ("PLAN.md","fit.py")}
    return base


def candidates():
    rng = np.random.default_rng(2412820)
    policies = [ring(BASE),ring(BASE[::-1])]
    while len(policies)<8:
        q = ring(rng.permutation(8))
        if not any(np.array_equal(q,g) for g in policies):
            policies.append(q)
    return policies


def reorder():
    rng = np.random.default_rng(2412821)
    return np.concatenate([rng.permutation(64),64+rng.permutation(256)])


def apply(data,cols):
    check(np.array_equal(np.sort(cols),np.arange(320)),"not a permutation")
    for start in range(0,len(data.x),2048):
        view = data.x[start:start+2048]
        view[:] = view[:,cols]


def sample_split(data):
    ids = np.flatnonzero(data.half==0)
    holdout = np.random.default_rng(2412822).permutation(ids)[:len(ids)//4]
    group = np.where(data.half==1,2,0)
    group[holdout] = 1
    subsets = [np.flatnonzero(group[data.ids]==i) for i in range(3)]
    check(sum(map(len,subsets))==len(data.ids) and all(len(q)>0 for q in subsets),"split")
    return subsets


def loss(data,heldout,q):
    _,ids = np.unique(data.ids[heldout],return_inverse=True)
    errors = (q-data.y[heldout])**2
    return float(np.mean(np.bincount(ids,weights=errors)/np.bincount(ids)))


def choose(values):
    check(values.ndim==2 and np.isfinite(values).all(),"selection")
    return int(values.mean(axis=0).argmin())


def train(repo,folder):
    t = perf_counter()
    data = load(repo,"train")
    clocks = {"read":perf_counter()-t}
    jobs = {}
    records = {}
    states = dict(histories=data.histories)
    a,h,b = sample_split(data)
    graphs = candidates()
    for layout in LAYOUTS:
        if layout=="shuffle":
            apply(data,reorder())
        scores = []
        for seed in SEEDS:
            values = []
            start = perf_counter()
            for i,g in enumerate(graphs):
                model,_,log = fit(data,a,seed,g)
                q,_ = predict(data.x[h],model,g,False)
                values.append(loss(data,h,q))
                jobs[f"{layout}_a_{seed}_{i}"] = log
            scores.append(values)
            clocks[f"{layout}_a_{seed}"] = perf_counter()-start
            print(layout,seed,"A finished",file=sys.stderr,flush=True)
        matrix = np.array(scores)
        selected = choose(matrix)
        records[layout] = dict(selected=selected,holdout=scores,
                               means=matrix.mean(axis=0).tolist())
        print(layout,"selected",selected,file=sys.stderr,flush=True)
        for seed in SEEDS:
            start = perf_counter()
            for j,g in enumerate([*graphs,graphs[selected]]):
                tag = f"{layout}_b_{seed}_{j}"
                p,_,jobs[tag] = fit(data,b,seed+100,g,None,j==8)
                states.update({tag+"_"+k:v for k,v in p.items()})
            clocks[f"{layout}_b_{seed}"] = perf_counter()-start
            print(layout,seed,"B finished",file=sys.stderr,flush=True)
    apply(data,np.argsort(reorder()))
    for seed in SEEDS:
        start = perf_counter()
        tag = f"mlp_b_{seed}"
        p,_,jobs[tag] = fit(data,b,seed+100,None)
        states.update({tag+"_"+k:v for k,v in p.items()})
        clocks[tag] = perf_counter()-start
        for stage in ("a","b"):
            rows = [q for name,q in jobs.items() if f"_{stage}_{seed}_" in name]
            check(len(rows)==(16 if stage=="a" else 18) and
                  len({q["initial"] for q in rows})==1 and len({q["order"] for q in rows})==1,
                  "unpaired optimization")
            if stage=="b":
                check(rows[0]["order"]==jobs[tag]["order"],"MLP batch order")
        check(jobs[f"stride_a_{seed}_0"]["initial"]!=jobs[f"stride_b_{seed}_0"]["initial"],
              "unintended carryover")
    inventory = {k:dict(dialogs=len(np.unique(data.ids[x])),steps=len(x),
                        digest=root(x.tolist())) for k,x in zip(("train_A","choose_A","train_B"),
                                                                 (a,h,b),strict=True)}
    costs = {}
    for stage in ("a","b"):
        fitted = [log for k,log in jobs.items() if f"_{stage}_" in k and not k.startswith("mlp")]
        costs[stage] = dict(fits=len(fitted),forward=sum(x["forward_bytes"] for x in fitted),
             backward=sum(x["backward_bytes"] for x in fitted),
             selection=len(fitted)*len(h)*BYTES if stage=="a" else 0)
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"selection.npz",**states)
    clocks["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"train.json").write_text(json.dumps(clocks,sort_keys=True,indent=1))
    compact = {name:{k:v for k,v in value.items() if k not in ("epochs","forward_bytes",
                                                              "backward_bytes")}
               for name,value in jobs.items()}
    return dict(inputs=data.meta,assignments=inventory,all_fits=compact,panels=records,
                order=[labels(g) for g in graphs],reorder_stamp=root(reorder().tolist()),
                cost=costs,stamp=stamp(states),program=signatures())


if __name__=="__main__":
    print(json.dumps(train(sys.argv[1],sys.argv[2]),sort_keys=True,indent=1,allow_nan=False))
