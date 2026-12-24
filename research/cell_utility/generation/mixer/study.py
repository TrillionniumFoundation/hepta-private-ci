"""Full training costs include data projection and held-owner mixture design."""
import json
from pathlib import Path
import sys
from time import process_time_ns as now

import numpy as np

from ..collisions import observations
from ..suffix import fit_sparse,counts_by_order,merge
from ..data import require,HERE
from .bank import train,project
from .solver import moments,solution,iterative,brier,loss,mle,forward,hidden


def gates(x,readouts):
    for k,v in readouts.items():
        if k=="bp":
            yield k,forward(x,v)[1]
        elif k in ("primary","gd"):
            yield k,np.clip(x@v,0.,1.)
        else:
            yield k,np.full(len(x),float(v))


def fit(repo,run):
    costs = {}
    for method in (("direct","hidden") if run%2==0 else ("hidden","direct")):
        start = now()
        owners,total,seen = fit_sparse(repo)
        read = now()
        bank = train(owners,statistics=method=="direct")
        ready = now()
        if method=="direct":
            m,r = moments(bank)
            solved = now()
            w = solution(m,r)
            end = now()
            costs["moments"] = solved-ready
            costs["solve"] = end-solved
            gd = iterative(m,r)
            costs["gradient"] = now()-end
            start_scalar = now()
            scalar = mle(bank)
            sq = float(np.clip(bank.target.sum()/bank.scale.sum(),0,1))
            costs["scalar"] = now()-start_scalar
            stat = bank
        else:
            nn = hidden(bank)
            end = now()
            costs["backprop"] = end-ready
            other = bank
        costs[method+"_input"] = read-start
        costs[method+"_design"] = ready-read
        costs[method] = end-start
    for name in ("x","group","weight","base","diff"):
        require(np.array_equal(getattr(stat,name),getattr(other,name)),"held-out discrepancy")
    models = dict(skip=0.,primary=w,gd=gd,bp=nn,scalar=scalar,squared=sq,half=.5,consecutive=1.)
    raw = stat.x@w
    require(np.all(np.isfinite(raw)),"weights")
    checks = {}
    for k,u in gates(stat.x,models):
        checks[k] = dict(loss=loss(stat,u),squared=brier(stat,u),mean_context_weight=float(u.mean()))
    def objective(v):
        return float(v@(m@v)-2*(r@v)+stat.offset.sum())
    gap = objective(gd)-objective(w)
    require(gap>=-1e-7 and abs(gap-(w-gd)@m@(w-gd))<1e-7,"objective gap")
    require(checks["scalar"]["loss"]<=min(checks[k]["loss"]
            for k in ("skip","consecutive","half","squared"))+1e-12,"scalar optimum")
    return models,total,seen,owners,dict(prefixes=len(raw),transitions=len(bank.group),
        symbols=int(stat.weight.sum()),width=len(w),mle=scalar,squared=sq,evals=checks,
        direct_objective=objective(w),gradient_gap=gap,normal_residual=float(np.linalg.norm(m@w-r)),
        clipped=int(np.count_nonzero((raw<0)|(raw>1))),unclipped=brier(stat,raw)),costs


def deletion(owners):
    # Owner zero transitions are fixed. Only its out-of-fold experts change.
    x = project(counts_by_order(merge(owners[1:])),*owners[0])
    y = project(counts_by_order(merge(owners[1:3]+owners[4:])),*owners[0])
    a,b = moments(x)
    c,d = moments(y)
    return dict(held=0,removed=3,prefixes=len(x.x),changed=int((x.x!=y.x).any(axis=1).sum()),
                matrix_shift=float(np.linalg.norm(a-c)),rhs_shift=float(np.linalg.norm(b-d)))


def contrast(rates,seed):
    methods = ("skip","consecutive","scalar","bp")
    d = np.column_stack([rates[k]-rates["primary"] for k in methods])
    rng = np.random.default_rng(seed)
    boot = np.empty((10000,len(methods)))
    for j in range(0,len(boot),100):
        boot[j:j+100] = d[rng.integers(0,len(d),(100,len(d)))].mean(axis=1)
    lo,hi = np.quantile(boot,[.025/8,1-.025/8],axis=0)
    return {k:dict(gain=float(d[:,i].mean()),bounds=[float(lo[i]),float(hi[i])],
                   passed=bool(lo[i]>=-.01 if k=="bp" else lo[i]>0))
            for i,k in enumerate(methods)}


def evaluate(repo,split,reference,table,models,seen):
    query,index,group,known,last,count = observations(repo,split,seen)
    f = project(table,query,np.bincount(index))
    rates,result = {},{}
    for k,u in gates(f.x,models):
        p = f.base+u[f.group]*f.diff
        cost = (-np.log2(p))[index]
        r = np.bincount(group,weights=cost)/count
        rates[k] = r
        result[k] = dict(loss=loss(f,u),squared=brier(f,u),macro=float(r.mean()),
                         end=float(cost[last].mean()),unseen=float(cost[~known].mean()),
                         seen=float(cost[known].mean()),weight=float(np.mean(u[f.group][index])))
    for key,name in (("skip","skip"),("primary","consecutive")):
        for k in ("loss","macro","unseen","end","seen"):
            require(abs(result[name][k]-reference[key][k])<1e-10,"endpoint drift")
    tests = contrast(rates,24122696 if split=="dev" else 24122697)
    unseen = result["primary"]["unseen"]<min(result[k]["unseen"] for k in ("skip","consecutive"))
    return dict(metrics=result,tests=tests,unseen=unseen,
                passed=unseen and all(t["passed"] for t in tests.values()))


def run(repo,index):
    models,total,seen,owners,record,costs = fit(repo,index)
    begin = now()
    event = deletion(owners)
    costs["deletion_probe"] = now()-begin
    table = counts_by_order(total)
    source = json.loads((HERE/"collision_results.json").read_bytes())["panels"]
    panels = {}
    for k in ("dev","test"):
        start = now()
        panels[k] = evaluate(repo,k,source[k]["points"]["full"],table,models,seen)
        costs[k+"_score"] = now()-start
    return dict(training=record,panels=panels,deletion=event,cpu_ns=costs,
                quality=all(x["passed"] for x in panels.values()))


def summary(runs):
    require(len(runs)==3,"repeats")
    times = [r.pop("cpu_ns") for r in runs]
    require(all(r==runs[0] for r in runs),"replication")
    a,b = [int(np.median([t[k] for t in times])) for k in ("direct","hidden")]
    return dict(**runs[0],measurements=times,median_direct=a,median_bp=b,
                faster=a<b,passed=a<b and runs[0]["quality"])


if __name__=="__main__":
    if sys.argv[1]=="summary":
        output = summary([json.loads(Path(p).read_bytes()) for p in sys.argv[2:]])
    else:
        output = run(Path(sys.argv[1]),int(sys.argv[2]))
    print(json.dumps(output,indent=2,sort_keys=True,allow_nan=False))
