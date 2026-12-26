"""Dual solve for the same softened multiclass margins, with independent residual checks."""
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.linalg import cho_factor,cho_solve,solve_triangular
import slot_fit as s
from slot_fit import check
from shared_cone import PENALTY


def restricted(k,b,seed,limit=96):
    """KKT complementarity. Batched pivots, then single pivots if the infeasible set stalls."""
    H = .5*(k+k.T)
    H.flat[::len(H)+1] += PENALTY
    support = seed.copy()
    best = len(b)+1
    patience = 3
    fallback = False
    y = np.zeros_like(b)
    for step in range(limit):
        ix = np.flatnonzero(support)
        y.fill(0)
        if len(ix):
            principal = H[np.ix_(ix,ix)]
            L = cho_factor(principal,overwrite_a=True,lower=True,check_finite=False)
            y[ix] = cho_solve(L,b[ix],check_finite=False)
        z = H@y-b
        bad = (support&(y<0))|(~support&(z < -1.e-10))
        n = int(bad.sum())
        if n==0:
            return y,step+1,fallback
        if n<best:
            best,patience = n,3
        elif patience:
            patience -= 1
        else:
            pivot = np.flatnonzero(bad)[-1]
            support[pivot] = not support[pivot]
            continue
        support ^= bad
    # No inexact active set is silently accepted.
    y = s.sc.reduced(k,b)
    return y,limit,True


def problem(e,a,z,penalty,margin):
    x = np.vstack((a.x,z.x))
    old = z.h@e.u.T
    h = np.vstack((a.h@e.u.T,old))
    winners = np.r_[a.y,old.argmax(1)]
    minimum = h-h[np.arange(len(h)),winners,None]
    minimum[:len(a.y)] += margin
    minimum[len(a.y):] *= .5
    minimum[np.arange(len(h)),winners] = -np.inf
    g = z.x.T@z.x/len(z.y)
    g += np.eye(len(g))*(penalty*np.trace(g)/len(g))
    return x,g,winners,minimum


def solve(x,g,u,w,b,rounds=24,cap=2048,witness=None):
    L = np.linalg.cholesky(g)
    v = solve_triangular(L,x.T,lower=True,check_finite=False)
    gram = v.T@v
    lift = solve_triangular(L.T,v,lower=False,check_finite=False)
    active = np.zeros_like(b,dtype=bool)
    positive = np.zeros_like(active)
    delta = np.zeros((x.shape[1],u.shape[1]))
    steps = []
    exits = "iterations"
    dual = 0.
    fallback = 0
    multipliers = np.zeros_like(b)
    for step in range(rounds):
        limits = s.sc.gaps(x@delta,u,w)
        resid = b-limits
        resid[active] = -np.inf
        col = resid.argmax(1)
        rows = np.flatnonzero(resid[np.arange(len(x)),col]>1.e-9)
        if not len(rows):
            exits = "complete"
            break
        if active.sum()+len(rows)>cap:
            exits = "capacity"
            break
        active[rows,col[rows]] = True
        positive[rows,col[rows]] = True
        i,j = np.nonzero(active)
        out = u[w[i]]-u[j]
        rhs = b[i,j]
        k = gram[np.ix_(i,i)]*(out@out.T)
        y,n,used = restricted(k,rhs,positive[i,j])
        check(np.all(y>=0) and np.isfinite(y).all(),"dual sign")
        positive[i,j] = y>0
        steps.append((len(rows),len(y),int((y>0).sum()),n))
        fallback += int(used)
        multipliers[i,j] = y
        delta = lift[:,i]@(y[:,None]*out)
        dual = float(rhs@y - .5*np.sum(delta*(g@delta)) - .5*PENALTY*(y@y))
    miss = b-s.sc.gaps(x@delta,u,w)
    r = np.maximum(miss,0.)
    penalty = float(np.sum(r*r)/(2*PENALTY))
    primal = float(.5*np.sum(delta*(g@delta))+penalty)
    if witness is not None:
        witness(multipliers)
    return delta,dict(steps=steps,condition=exits,fallback=fallback,dual=dual,primal=primal,
                absolute_gap=primal-dual,relative_gap=(primal-dual)/max(1.,abs(primal)),
                largest=float(r.max()),omitted=float(np.maximum(miss[~active],0).max(initial=0)),
                negative=int(np.sum(multipliers<0)))


def fit(e,a,z,idx):
    x,g,w,b = problem(e,a,z,*s.MENU["cone"][idx])
    return solve(x,g,e.u,w,b)


def train(root):
    e = s.h.Engine(root)
    result = {}
    for tag in (False,True):
        a,z = s.train(e,tag)
        rows = []
        for idx in range(8):
            start = time.process_time_ns()
            patch,report = fit(e,a,z,idx)
            report.update(cpu_ns=time.process_time_ns()-start,idx=idx,
                          matrix=s.p.digest(e.w+e.materialize(patch)))
            rows.append(report)
            print(int(tag),idx,report["condition"],report["fallback"],report["steps"][-1],
                  report["relative_gap"],report["cpu_ns"],file=sys.stderr,flush=True)
        result[str(int(tag))] = rows
    return result


if __name__=="__main__":
    print(json.dumps(train(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
