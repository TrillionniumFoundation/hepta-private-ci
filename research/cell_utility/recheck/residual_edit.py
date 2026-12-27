"""Reachability and finite precision on the original six checkpoint fixtures."""
from time import perf_counter_ns
from statistics import median
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits
from .residual2355 import REV,read,tensors,decode
from .verify import require


def geometry(case,task):
    a,b,c,w = (v.astype(np.float64) for v in tensors(case,task))
    x = np.array([u["features"] for u in case["cases"]],dtype=np.float32).astype(np.float64)
    require(x.shape==(8,384) and np.isfinite(x).all(),"inputs")
    t = x@a.T
    z = x+t@b.T
    base = z@w.T+c
    return (a,b,c,w),x,t,z,base


def request(base,i,task):
    target = base.copy()
    if task=="semantic":
        j = 0
        target[i,j] = -1. if base[i,j]>=0 else 1.
    elif task=="skill":
        j = (int(base[i,:7].argmax())+1)%7
        target[i,j] = base[i,:7].max()+1.
    else:
        raise ValueError(task)
    return target,j,target[i,j]-base[i,j]


def pin(m):
    u,s,v = np.linalg.svd(m,full_matrices=False)
    k = int(np.sum(s>s[0]*np.finfo(s.dtype).eps*max(m.shape)))
    inv = (v[:k].T/s[:k])@u[:,:k].T
    return inv,dict(rank=k,rows=len(m),cols=m.shape[1],
                    largest=float(s[0]),smallest_kept=float(s[k-1]) if k else None,
                    condition_kept=float(s[0]/s[k-1]) if k else None)


def descent(z,d,conjugate,limit=512):
    # One readout row receives all the signal. Other rows stay unchanged.
    v = np.zeros(z.shape[1])
    r = d.copy()
    g = r@z
    p = g.copy()
    g2 = g@g
    tol2 = 1e-16*(d@d)
    steps = 0
    while steps<limit and r@r>tol2:
        h = z@p
        h2 = h@h
        if not (h2>0 and g2>0):
            break
        alpha = g2/h2
        v += alpha*p
        r -= alpha*h
        g = r@z
        g2prev,g2 = g2,g@g
        p = g+(g2/g2prev)*p if conjugate else g
        steps += 1
    return v,steps


def ordered(params,x):
    a,b,c,w = [p.astype(np.float32) for p in params]
    def mm(u,m):
        return np.cumsum(u[:,None,:]*m[None,:,:],axis=-1,dtype=np.float32)[:,:,-1]
    x = x.astype(np.float32)
    return mm(x+mm(mm(x,a),b),w)+c


def f32_checks(pred,target,task,i,j):
    require(pred.dtype==np.float32 and np.isfinite(pred).all(),"f32")
    err = abs(pred-target)
    ok = err<=1e-4+1e-5*abs(target)
    typed = [decode(p,task)==decode(t.astype(np.float32),task)
             for p,t in zip(pred,target,strict=True)]
    protected = np.ones_like(pred,dtype=bool)
    protected[i,j] = False
    return dict(accepted=bool(ok.all() and all(typed)),target_value=typed[i],
                target_score=bool(ok[i,j]),protected_scores=bool(ok[protected].all()),
                max_protected=float(err[protected].max()),
                protected_values=sum(typed)-int(typed[i]),at_request=float(err[i,j]))


def updates(params,x,t,z,base,i,task,inv):
    a,b,c,w = params
    target,j,change = request(base,i,task)
    d = (target-base)[:,j]
    da = np.outer(inv["wb"][:,j],inv["x"][:,i])*change
    db = np.outer(inv["w"][:,j],inv["t"][:,i])*change
    yield "A",(a+da,b,c,w),da,0
    yield "B",(a,b+db,c,w),db,0
    for key in ("W","CGLS","GD"):
        if key=="W":
            v,n = inv["z"][:,i]*change,0
        else:
            v,n = descent(z,d,key=="CGLS")
        revised = w.copy()
        revised[j] += v
        yield key,(a,b,c,revised),v,n


def check(case,task):
    params,x,t,z,base = geometry(case,task)
    a,b,c,w = params
    mats = dict(w=w,x=x,t=t,z=z,wb=w@b)
    inv,info = {},{}
    for key,m in mats.items():
        inv[key],info[key] = pin(m)
    # Check the null-space residual against the exact projection norm.
    out = []
    for i in range(8):
        target,j,change = request(base,i,task)
        expected = dict(A=np.linalg.norm((w@b)@inv["wb"][:,j])**2*(x@inv["x"][:,i])[i],
                        B=np.linalg.norm(t@inv["t"][:,i])**2*(w@inv["w"][:,j])[j],
                        W=(z@inv["z"][:,i])[i])
        row = dict(i=i,j=j,change=change,methods={})
        for key,model,step,n in updates(params,x,t,z,base,i,task,inv):
            ap,bp,cp,wp = model
            diff = (x+x@ap.T@bp.T)@wp.T+cp-target
            rel = float(np.linalg.norm(diff)/abs(change))
            if key in expected:
                require(abs(rel**2+expected[key]-1)<2e-10,"projection")
            obs = f32_checks(ordered(model,x),target,task,i,j)
            row["methods"][key] = dict(rel=rel,solved=rel<=1e-8,norm=float(np.linalg.norm(step)),
                                       steps=n,**obs)
        out.append(row)
    return dict(seed=case["seed"],task=task,geometry=info,requests=out)


def bench(case,task):
    params,x,t,z,base = geometry(case,task)
    def prep():
        a,b,c,w = params
        mat = x+x@a.T@b.T
        return mat,mat@w.T+c
    rhs = []
    for i in range(8):
        target,j,d = request(base,i,task)
        rhs.append((target-base)[:,j])
    pre = pin(z)[0]
    def cold(d):
        return pin(z)[0]@d
    def reuse(d):
        return pre@d
    def gd(d):
        return descent(z,d,False)[0]
    def cgls(d):
        return descent(z,d,True)[0]
    fns = [cold,reuse,gd,cgls]
    times = {f.__name__:[] for f in fns}
    times["prep"] = []
    for r in range(9):
        tick = perf_counter_ns()
        zz,bb = prep()
        times["prep"].append(perf_counter_ns()-tick)
        require(np.array_equal(zz,z) and np.array_equal(bb,base),"prep")
        for k in range(len(fns)):
            f = fns[(r+k)%len(fns)]
            tick = perf_counter_ns()
            got = [f(d) for d in rhs]
            times[f.__name__].append(perf_counter_ns()-tick)
            require(np.isfinite(got).all(),"cost")
    return dict(seed=case["seed"],task=task,ns=times,
                median_ns={k:median(v[1:]) for k,v in times.items()})


def summary(rows):
    methods = {}
    for name in ("A","B","W","CGLS","GD"):
        v = [r["methods"][name] for group in rows for r in group["requests"]]
        methods[name] = {k:sum(a[k] for a in v) for k in
                         ("solved","accepted","target_value","target_score","protected_scores","protected_values")}
        for k in ("rel","norm","steps","max_protected","at_request"):
            z = [a[k] for a in v]
            methods[name][k] = [min(z),median(z),max(z)]
    return methods


def run(repo):
    cases = [(read(repo,i,t),t) for i in (731,732,733) for t in ("semantic","skill")]
    rows = [check(c,t) for c,t in cases]
    cost = [bench(c,t) for c,t in cases]
    return dict(revision=REV,summary=summary(rows),groups=rows,
                synthetic_requests=True,holdout=False,published_model=False),cost


if __name__=="__main__":
    with threadpool_limits(limits=1):
        data,time = run(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(time,sort_keys=True,indent=2)+"\n")
    print(json.dumps(data,sort_keys=True,indent=2))
