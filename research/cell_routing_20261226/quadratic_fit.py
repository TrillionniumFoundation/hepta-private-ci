"""Same input and square activation. The coefficient penalty matches the lifted objective."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock

import numpy as np
from threadpoolctl import threadpool_info

from dialogue_fit import digest,prepare
from dialogue_model import fit,select
from optimizers import adam_steps
from prefix import HERE,require
from quadratic import (D,N,P,RIDGE,S,canonical,compiled,expand,explicit,forward,gradient_check,
                       lift,loss_grad,moments,objective)

INPUTS = ("QUADRATIC_PLAN.md","quadratic.py","quadratic_counts.cc","quadratic_fit.py",
          "dialogue_data.py","dialogue_fit.py","dialogue_inputs.json","dialogue_model.py",
          "dialogue_fit1.json","dialogue_fit2.json","dialogue_results.json",
          "optimizers.py","compact.py")


def direct(api,tr,dv):
    start = clock()
    h = moments(api,tr.x,tr.y)
    counted = clock()
    gram,rhs = expand(api,h)
    expanded = clock()
    gram.flat[::P+1] += RIDGE
    theta = np.linalg.solve(gram,rhs)
    solved = clock()
    params = lift(theta)
    mapped = clock()
    values = forward(dv.x,params).ravel()
    r = select(dv.y,values)
    stop = clock()
    timers = dict(count=counted-start,expand=expanded-counted,solve=solved-expanded,
                  spectral=mapped-solved,dev=stop-mapped,total=stop-start)
    require(h[0]==len(tr.y) and h[S]==tr.y.sum(), "training coverage")
    actual = canonical(params)
    residual = gram@actual-rhs
    mapping_error = float(np.abs(actual-theta).max())
    worst = 0.
    for i in range(0,len(dv.x),512):
        x = dv.x[i:i+512].astype(float)
        diff = explicit(x)@theta-values[i:i+512,None]
        worst = max(worst,float(np.abs(diff).max()))
    subset = tr.x[::157].astype(float)
    tr_err = float(np.max(np.abs(explicit(subset)@theta-forward(subset,params))))
    require(max(worst,tr_err,mapping_error)<1e-10, "representation")
    sample = tr.x[::991]
    labels = tr.y[::991]
    small = explicit(sample.astype(float))
    g,b = expand(api,moments(api,sample,labels))
    require(np.array_equal(g,small.T@small) and np.array_equal(b[:,0],small.T@labels), "explicit")
    rng = np.random.default_rng(52834)
    indices = np.sort(rng.choice(P,size=80,replace=False))
    from quadratic import FIRST,SECOND
    cols = np.empty((len(tr.y),len(indices)))
    for j,i in enumerate(indices):
        cols[:,j] = tr.x[:,i] if i<D else tr.x[:,FIRST[i-D]]*tr.x[:,SECOND[i-D]]
    require(np.array_equal(cols.T@cols+RIDGE*np.eye(len(indices)),gram[np.ix_(indices,indices)]) and
            np.array_equal(cols.T@tr.y,rhs[indices,0]),"full data submatrix")
    checks = dict(mapping=mapping_error,dev=worst,training=tr_err,explicit_rows=len(small),
                  full_columns=len(indices),residual=float(np.max(np.abs(residual))),
                  numerical_gap_bound=float(np.sum(residual**2)/(2*RIDGE)),nonzero=int((h>0).sum()),
                  bytes=h.nbytes,counts_sha256=sha256(h.tobytes()).hexdigest())
    return params,dict(r,check=checks),timers,gram,rhs


def bp(tr,dv,name):
    begin = clock()
    x,y = tr.x.astype(float),tr.y[:,None].astype(float)
    initial = fit(x,y)
    u = np.random.default_rng(528).normal(0,1/8,(D,N))
    start = [initial,u,np.zeros((N,1))]
    setup = clock()-begin
    stages,elapsed = [],[]
    winner = None
    for step,p in adam_steps(start,lambda z:loss_grad(x,y,z,name)[1]):
        row = select(dv.y,forward(dv.x,p).ravel())
        stages.append(dict(row,step=step))
        if winner is None or row["numerator"]>winner["numerator"]:
            winner = stages[-1]
            params = [a.copy() for a in p]
        elapsed.append(clock()-begin)
    total = clock()-begin
    meta = dict(winner,stages=stages,final_objective=objective(x,y,p),
                final_native_loss=loss_grad(x,y,p,name)[0])
    return params,meta,dict(initial=setup,through=elapsed,total=total)


def main(folder,weights):
    require(all(r["num_threads"]==1 for r in threadpool_info()),"single threaded")
    out = dict(code={p:sha256((HERE/p).read_bytes()).hexdigest() for p in INPUTS},
               methods={},ns={},gradient=gradient_check())
    tr,dv,_ = prepare(folder)
    x,y = tr.x.astype(float),tr.y[:,None].astype(float)
    storage = {}
    with compiled(out) as api:
        p,r,t,gram,rhs = direct(api,tr,dv)
    out["ns"]["build"] = out.pop("build_ns")
    optimum = objective(x,y,p)
    best = canonical(p)
    for kind in ("direct","weights","coefficients"):
        if kind!="direct":
            p,r,t = bp(tr,dv,kind)
        out["ns"][kind] = t
        theta = canonical(p)
        loss = objective(x,y,p)
        gap = loss-optimum
        delta = theta-best
        centered = float((delta.T@gram@delta).item()/2)
        residual = float(np.abs(gram@theta-rhs).max())
        require(gap>=-1e-8 and abs(gap-centered)<1e-6, "optimality")
        out["methods"][kind] = dict(r,digest=digest(p),common_loss=loss,gap=gap,
                                    centered=centered,residual=residual)
        storage.update({f"{kind}_{j}":a for j,a in enumerate(p)})
    with weights.open("xb") as f:
        np.savez(f,**storage)
    print(json.dumps(out,sort_keys=True,indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]))
