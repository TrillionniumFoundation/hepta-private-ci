"""Charge factorization at the start of each fixed-design replay."""
from time import perf_counter_ns
from statistics import median
import json
import sys
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_limits
from .residual_edit import pin,descent,request,require
from .residual_rank import design


def repeat(g,task,count):
    z,base = g["z"],g["base"]
    def rhs(i):
        target,j,_ = request(base,i,task)
        return target[:,j]-base[:,j]
    cols = [rhs(i) for i in range(count)]
    y = np.column_stack(cols)
    def individual():
        return np.column_stack([pin(z)[0]@d for d in cols])
    def shared():
        p = pin(z)[0]
        return np.column_stack([p@d for d in cols])
    def batch():
        return pin(z)[0]@y
    def cgls():
        return np.column_stack([descent(z,d,True)[0] for d in cols])
    def chol():
        # Only for these full-row-rank panels. Squaring the condition
        # number may be unacceptable on other inputs.
        f = np.linalg.cholesky(z@z.T)
        return z.T@np.linalg.solve(f.T,np.linalg.solve(f,y))
    def dual():
        return z.T@np.linalg.solve(z@z.T,y)
    methods = (individual,shared,batch,cgls,chol,dual)
    names = [m.__name__ for m in methods]
    ns = {n:[] for n in names}
    err = {n:[] for n in names}
    diff = {n:[] for n in names}
    reference = batch()
    for rep in range(19):
        for j in range(len(methods)):
            i = (rep+j)%len(methods)
            n = names[i]
            start = perf_counter_ns()
            v = methods[i]()
            ns[n].append(perf_counter_ns()-start)
            rel = np.linalg.norm(z@v-y,axis=0)/np.linalg.norm(y,axis=0)
            err[n].append(float(rel.max()))
            diff[n].append(float(np.linalg.norm(v-reference)/np.linalg.norm(reference)))
            require(np.isfinite(v).all() and np.isfinite(rel).all(),"nonfinite")
    return dict(count=count,rows=len(z),ns=ns,medians={n:median(ns[n][1:]) for n in names},
                max_rel={n:max(err[n]) for n in names},max_delta={n:max(diff[n]) for n in names})


def collect(repo):
    rows = []
    totals = []
    names = ("individual","shared","batch","cgls","chol","dual")
    for p in (False,True):
        for seed in (731,732,733):
            for task in ("semantic","skill"):
                g = design(repo,seed,task,p)
                for k in (1,2,4,8):
                    rows.append(dict(seed=seed,task=task,**repeat(g,task,k)))
        for k in (1,2,4,8):
            r = [v for v in rows if v['count']==k and v['rows']==(16 if p else 8)]
            require(len(r)==6,"panels")
            totals.append(dict(count=k,rows=r[0]["rows"],ns={n:sum(v["medians"][n] for v in r) for n in names},
                               max_rel={n:max(v["max_rel"][n] for v in r) for n in names}))
    return dict(summary=totals,rows=rows)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(collect(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
