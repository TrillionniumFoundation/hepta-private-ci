"""Small convex readout, no differentiation through any of the experts."""
from itertools import combinations

import numpy as np

from chapter_replication import check

LIMIT = 160
TOL = 1.e-6


def design(p):
    check(p.dtype==np.float64 and p.ndim==2 and len(p)>0 and p.shape[1]>=2 and
          np.all((p>0)&(p<=1)),"probabilities")
    return np.ascontiguousarray(p)


def oracle(arrays,w):
    # One forward scan per domain and accepted or rejected weight query.
    value,grad,hess = [],[],[]
    for p in arrays:
        q = p@w
        check(np.all(q>0) and np.isfinite(q).all(),"observations")
        value.append(-np.log(q).mean())
        z = p/q[:,None]
        grad.append(-z.mean(axis=0))
        hess.append((z.T@z)/len(p))
    return np.array(value),np.array(grad),np.array(hess)


def barrier(f,h,j,w,mu):
    # Exactly eliminate the epigraph intercept in the barrier problem.
    offset = f.max()-f
    lo,hi = mu,mu*len(f)
    for _ in range(52):
        a = (lo+hi)/2
        if (mu/(offset+a)).sum()>1:
            lo = a
        else:
            hi = a
    slack = offset+hi
    dual = mu/slack
    dual /= dual.sum()
    c = mu/slack**2
    mean = (c/c.sum())@h
    scatter = h-mean[None,:]
    H = np.tensordot(dual,j,axes=1)+scatter.T@(scatter*c[:,None])+np.diag(mu/w**2)
    b = f.max()+hi-mu*(np.log(slack).sum()+np.log(w).sum())
    return b,dual@h-mu/w,H,dual


def linear_bound(f,h,w,dual):
    # For any point on the simplex, lower bound the maximum by a convex
    # combination, linearise each loss and minimise that plane at a vertex.
    g = dual@h
    return float(dual@f-g@w+g.min())


def newton(w,g,H):
    # Use relative coordinates to keep the boundary terms well scaled.
    n = len(w)
    K = np.zeros((n+1,n+1))
    K[:-1,:-1] = H*w[:,None]*w[None,:]
    K[-1,:-1] = K[:-1,-1] = w
    z = np.linalg.solve(K,np.r_[-g*w,0.])
    return w*z[:-1]


def improve_dual(f,h,w,dual):
    # Solve the tiny max-min game of supporting planes. Only dual variables
    # move here. Feasibility of each returned lower bound follows by direct
    # substitution even in rank-deficient games.
    m,n = h.shape
    if m==1 or m>5:
        return dual
    pay = (f-h@w)[:,None]+h
    score = (dual@pay).min()
    for r in range(1,min(m,n)+1):
        for I in combinations(range(m),r):
            for J in combinations(range(n),r):
                mat = pay[np.ix_(I,J)].T
                lhs = np.vstack((np.ones(r),mat[1:]-mat[:1]))
                try:
                    z = np.linalg.solve(lhs,np.r_[1.,np.zeros(r-1)])
                except np.linalg.LinAlgError:
                    continue
                if not np.isfinite(z).all() or np.min(z)<-1.e-8:
                    continue
                a = np.zeros(m)
                a[list(I)] = np.maximum(z,0.)
                if not (0<a.sum()<2):
                    continue
                a /= a.sum()
                val = (a@pay).min()
                if val>score:
                    dual,score = a,val
    return dual


def solve(arrays,baseline,average=False):
    p = list(map(design,arrays))
    m,n = len(p),p[0].shape[1]
    ref = np.asarray(baseline,dtype=np.float64)
    check(ref.shape==(m,) and np.isfinite(ref).all() and all(x.shape[1]==n for x in p),"shape")
    rows = 0
    def point(w):
        nonlocal rows
        check(rows<LIMIT and np.all(w>0) and abs(w.sum()-1)<1.e-12,"weights")
        rows += 1
        v,g,H = oracle(p,w)
        f = v-ref
        if average:
            return tuple(x.mean(axis=0,keepdims=True) for x in (f,g,H))
        return f,g,H
    mu = .04
    w = np.full(n,1./n)
    q = point(w)
    best = None
    feasible = None
    trace = []
    while True:
        f,h,j = q
        v,g,H,a = barrier(f,h,j,w,mu)
        ub = float(f.max())
        lb = linear_bound(f,h,w,a)
        gap = ub-lb
        check(gap>=-1.e-10 and np.isfinite(gap),"bound")
        trace.append([rows,mu,ub,lb])
        if best is None or gap<best["gap"]:
            best = dict(w=w.tolist(),dual=([1./m]*m if average else a.tolist()),
                        upper=ub,lower=lb,gap=gap,query=rows,mu=mu)
        if feasible is None or ub<feasible[0]:
            feasible = (ub,w,f,h,a,rows,mu)
        if gap<=TOL or rows>=LIMIT:
            break
        d = newton(w,g,H)
        slope = g@d
        if -slope<=.01*mu:
            if mu<=1.e-12:
                break
            mu *= .16
            continue
        neg = d<0
        check(neg.any(),"descent")
        step = min(1.,.995*float(np.min(-w[neg]/d[neg])))
        while rows<LIMIT and step>1.e-13:
            y = w+step*d
            y /= y.sum()
            trial = point(y)
            if barrier(*trial,y,mu)[0]<=v+.01*step*slope:
                q,w = trial,y
                break
            step *= .5
        else:
            break
    if not average and len(p)>1:
        ub,w,f,h,a,at,mu = feasible
        a = improve_dual(f,h,w,a)
        lb = linear_bound(f,h,w,a)
        check(ub-lb>=-1.e-10,"dual bound")
        if ub-lb<best["gap"]:
            best = dict(w=w.tolist(),dual=a.tolist(),upper=ub,lower=lb,gap=ub-lb,query=at,mu=mu)
    best.update(evaluations=rows,updates=sum(r[0]!=s[0] for r,s in zip(trace,trace[1:])),
                visits=rows*sum(map(len,p)),resolved=best["gap"]<=1.e-4)
    return best
