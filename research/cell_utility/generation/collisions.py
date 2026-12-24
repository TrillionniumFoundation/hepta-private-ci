"""Evaluate each distinct suffix once and weight its occurrences by dialogue."""
import json
from pathlib import Path
import sys
import time

import numpy as np

from .suffix import keys,merge,fit_sparse,counts_by_order,predictions
from .data import HERE,require,stream,END


def observations(repo,split,seen):
    blobs,groups,known = [],[],[]
    gid = 0
    for _,p in stream(repo,split):
        blobs.append(keys(p))
        groups.append(np.repeat(gid+p.group,p.size))
        known.append(np.repeat([s in seen for s in p.strings],p.size))
        gid += int(p.group.max()+1)
    all_ids = np.concatenate(blobs)
    unique,index = np.unique(all_ids,return_inverse=True)
    group = np.concatenate(groups)
    require(int(group.max())+1==gid,"groups")
    return (unique,index.ravel(),group,np.concatenate(known),(all_ids&511)==END,np.bincount(group))


def evaluate(table,panel,n):
    query,index,group,seen,last,count = panel
    p = predictions(table,query,n)
    result,rates = {},{}
    for method,q in p.items():
        require(np.all((q>0)&(q<=1)),"probability")
        cost = (-np.log2(q))[index]
        r = np.bincount(group,weights=cost)/count
        rates[method] = r
        result[method] = dict(macro=float(r.mean()),loss=float(cost.mean()),
                seen=float(cost[seen].mean()),unseen=float(cost[~seen].mean()),
                end=float(cost[last].mean()),payload=float(cost[~last].mean()))
    return result,rates


def compare(mean,pooled,seed):
    d = np.column_stack([pooled["hashed"],pooled["skip"],mean])-pooled["primary"][:,None]
    rng = np.random.default_rng(seed)
    boot = np.empty((10000,3))
    n = len(d)
    for j in range(0,len(boot),100):
        boot[j:j+100] = d[rng.integers(0,n,(100,n))].mean(axis=1)
    q = np.quantile(boot,[.025/6,1-.025/6],axis=0)
    return {name:dict(delta=float(d[:,i].mean()),adjusted=q[:,i].tolist(),passed=bool(q[0,i]>0))
            for i,name in enumerate(("hashed","skip","mean_single"))}


def groups(owners,total):
    for j,m in enumerate(owners):
        yield f"single{j}",1,m
    for n in (2,4):
        yield f"first{n}",n,merge(owners[:n])
        yield f"last{n}",n,merge(owners[-n:])
    yield "full",8,total


def run(repo):
    begin = time.process_time_ns()
    owners,total,seen = fit_sparse(repo)
    trained = time.process_time_ns()
    panel = {k:observations(repo,k,seen) for k in ("dev","test")}
    prepared = time.process_time_ns()
    ref = json.loads((HERE/"results.json").read_bytes())
    result = {k:dict(points={}) for k in panel}
    sizes = {}
    rates = {k:{} for k in panel}
    for key,n,table in groups(owners,total):
        g = counts_by_order(table)
        sizes[key] = {str(j):dict(transitions=len(g[j][0]),contexts=len(g[j][2])) for j in g if j}
        for split,view in panel.items():
            point,per_group = evaluate(g,view,n)
            result[split]["points"][key] = point
            rates[split][key] = per_group
        del g
    for k,s in result.items():
        prior = ref["panels"][k]["scores"]["five"]
        pooled = s["points"]["full"]
        for field in ("macro","seen","unseen","end","loss"):
            require(abs(pooled["hashed"][field]-prior["bps" if field=="loss" else field])<1e-10,
                    "prior mismatch")
        mean = np.mean([rates[k][f"single{i}"]["primary"] for i in range(8)],axis=0)
        tests = compare(mean,rates[k]["full"],24122694 if k=="dev" else 24122695)
        gain = s["points"]["single0"]["primary"]["unseen"]-pooled["primary"]["unseen"]
        s.update(tests=tests,unseen_gain=gain,
                 passed=gain>0 and all(c["passed"] for c in tests.values()))
    finish = time.process_time_ns()
    return dict(panels=result,distinct=sizes,
        wire_bytes=sum(12+12*len(x[0]) for x in owners),removed=3,restored=True,
        cpu_ns=dict(fit=trained-begin,read=prepared-trained,score=finish-prepared),
        passed=all(s["passed"] for s in result.values()))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
