"""Ablate current and prior messages. Never reselect the method projection."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np
from scipy.sparse import csr_matrix

from prefix import root
from ...dialogue import events
from ...score import decide
from ..model import learn,decisions,require
from ..score import dev_files,choose,summary
from .inputs import batch,matrix,shift,signed,VIEWS
from .fit import fit,HERE


def record(counter,x,y):
    x = x.copy()
    x.eliminate_zeros()
    x.sort_indices()
    for i,t in enumerate(y):
        a = slice(x.indptr[i],x.indptr[i+1])
        # Keep the full sparse tuple, avoiding an assumption about digest collisions.
        key = x.indices[a].tobytes(),x.data[a].tobytes()
        counter[key][t] += 1


def bin_summary(pred,y,g,first):
    good = pred==y
    count = np.bincount(g)
    require((count>0).all(),"empty dialogue")
    rates = np.bincount(g,weights=good)/count
    missed = int(((pred==0)&(y==1)).sum())
    extra = int(((pred==1)&(y==0)).sum())
    ties = int((pred<0).sum())
    require(missed+extra+ties+good.sum()==len(y),"binary ledger")
    metrics = {}
    for name,part in (("first",first),("after",~first)):
        mask = part&(y==1)
        metrics[name] = dict(calls=int(mask.sum()),accepted=int((pred[mask]==1).sum()),
            decisions=int(part.sum()),correct=int(good[part].sum()))
    return dict(hit=float(rates.mean()),step=float(good.mean()),ties=ties,extra=extra,
                missed=missed,by_stage=metrics)


def contrasts(rates):
    n = len(rates["cross"])
    names = ("frozen","user")
    d = np.array([rates["cross"]-rates[name] for name in names]).T
    rng = np.random.default_rng(24122684)
    draws = np.empty((10000,2))
    for i in range(0,len(draws),100):
        ix = rng.integers(0,n,(100,n))
        draws[i:i+100] = d[ix].mean(axis=1)
    intervals = np.quantile(draws,[.0125,.9875],axis=0)
    return {name:dict(delta=float(d[:,j].mean()),interval=intervals[:,j].tolist(),
                      passed=bool(intervals[0,j]>0)) for j,name in enumerate(names)}


def panel(repo,split,heads,model):
    dev = split=="dev"
    source = dev_files(repo) if dev else events.data(repo,"test")
    parent = HERE.parent if dev else HERE.parents[1]/"dialogue"
    lock = json.loads((parent/"results.json").read_bytes())
    files,ids = {},[]
    values = defaultdict(list)
    aliases = defaultdict(lambda:defaultdict(lambda:[0,0]))
    methods = {a[1] for a in model.original}
    for name,sha,items in source:
        files[name] = sha
        vs,y,g,keys = batch(items)
        old,_,old_keys,_,_ = events.batches(items)
        require(np.array_equal(old.group,g) and np.array_equal(old.answers[:,1],y) and
                old_keys==keys,"changed reference")
        values["groups"].append(g+len(ids))
        values["first"].append(np.array([v.calls==0 for v in vs]))
        values["y"].append(y)
        ids.extend(keys)
        x = matrix(vs)
        values["frozen"].append(decide(old.features@model.gate))
        record(aliases["frozen"],csr_matrix(old.features),y)
        for k,ix in VIEWS.items():
            u = x[:,ix]
            values[k].append(decide(u@heads[k]))
            record(aliases[k],u,y)
        decoy = matrix(shift(vs,g))
        values["shifted"].append(decide(decoy@heads["cross"]))
        record(aliases["shifted"],decoy,y)
        if dev:
            xx,zz,first,pairs = zip(*(s for item in items for s in decisions(item)))
            truth = np.array([-1 if a is None else model.available.index(a) for a in pairs])
            require(np.array_equal(first,values["first"][-1]) and np.array_equal(truth>=0,y),
                    "method labels")
            values["truth"].append(truth)
            values["kind"].append(np.array([0 if a is None else 1 if a in model.original else
                                             2 if a[1] in methods else 3 for a in pairs]))
            rank = model.rank(np.stack(xx),np.stack(zz))
            for method in ("projected","combined"):
                values[method].append(choose(rank[method]))
    signed.cache_clear()
    require(files==lock["files"] and root(sorted(ids))==lock["roster" if dev else "test_roster"],
            "source identity")
    rows = {k:np.concatenate(v) for k,v in values.items()}
    g,y,first = rows["groups"],rows["y"],rows["first"]
    binary = {k:bin_summary(rows[k],y,g,first) for k in aliases}
    collisions = {k:dict(unique=len(c),ambiguous=sum(min(v)>0 for v in c.values()),
                    minimum_errors=sum(min(v) for v in c.values())) for k,c in aliases.items()}
    data = dict(dialogues=len(ids),n=len(y),calls=int(y.sum()),features=collisions,binary=binary,
                changed_from_full={k:int((rows[k]!=rows["cross"]).sum()) for k in aliases})
    if dev:
        tests = {}
        for m in ("projected","combined"):
            stats,rates = {},{}
            for k in aliases:
                stats[k],rates[k] = summary(rows["truth"],rows[m],rows[k],g,first,rows["kind"])
            require(stats["frozen"]==lock["methods"][m],"control changed")
            data[m] = stats
            tests[m] = contrasts(rates)
        ok = (binary["cross"]["extra"]<=binary["frozen"]["extra"] and
              binary["cross"]["missed"]<binary["frozen"]["missed"])
        data.update(comparisons=tests,error_check=ok,
                    passed=ok and all(t["passed"] for t in tests["projected"].values()))
    return data


def run(repo):
    heads,trained = fit(repo)
    require(trained==json.loads((HERE/"frozen.json").read_bytes()),"call timer drift")
    model,_,frozen = learn(repo)
    require(frozen==json.loads((HERE.parent/"frozen.json").read_bytes()),"ranker drift")
    return dict(fit=root(trained),ranker=root(frozen),dev=panel(repo,"dev",heads,model),
                test=panel(repo,"test",heads,model))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
