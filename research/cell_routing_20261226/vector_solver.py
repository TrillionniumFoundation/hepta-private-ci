"""Only the binary column sums, right hand side and matrix products reach PCG."""
from time import perf_counter_ns as clock

import numpy as np
from scipy.linalg import cho_factor,cho_solve
from scipy.sparse import csc_matrix

from prefix import require
from quadratic import N,D,P,FIRST,SECOND,RIDGE

STEPS = (1,2,4,6,8,12,16,24,32,48,64,96,128)
MODES = ("diagonal","gaussian","binary")


def centered(s):
    require(s.shape==(P,) and s[N]>0 and np.all((s>=0)&(s<=s[N])),"column sums")
    mu = s[:N]/s[N]
    raw = np.diag(mu)
    i,j = FIRST,SECOND
    raw[i,j] = raw[j,i] = s[D:]/s[N]
    c = raw-np.outer(mu,mu)
    v = c.diagonal()
    covariance = c[i,j]
    product_var = v[i]*v[j]+(1-2*mu[i])*(1-2*mu[j])*covariance-covariance**2
    require(product_var.min()>-1e-12,"pair variance")
    t = np.eye(P)
    t[N,:N] = -mu
    t[N,D:] = mu[i]*mu[j]-covariance
    k = np.arange(D,P)
    t[i,k] = -mu[j]
    t[j,k] = -mu[i]
    return csc_matrix(t),c,np.maximum(0.,product_var)


def prepare(s,mode):
    require(mode in MODES,"preconditioner")
    if mode=="diagonal":
        return lambda v:v/(s+RIDGE)
    t,c,var = centered(s)
    i,j = FIRST,SECOND
    g = c[np.ix_(i,i)]*c[np.ix_(j,j)]+c[np.ix_(i,j)]*c[np.ix_(j,i)]
    if mode=="binary":
        den = g.diagonal()
        scale = np.sqrt(np.divide(var,den,out=np.zeros_like(var),where=den>0.))
        g *= scale[:,None]
        g *= scale
    h = (t.T@t).toarray()*RIDGE
    h[:N,:N] += s[N]*c
    h[N,N] += s[N]
    h[D:,D:] += s[N]*g
    chol = cho_factor(h,lower=True,overwrite_a=True,check_finite=True)
    return lambda v:t@cho_solve(chol,t.T@v,check_finite=False)


def iterate(op,mode,times,steps=STEPS):
    start = clock()
    s,b = op.counts
    pre = prepare(s,mode)
    times["setup"] = clock()-start
    timer = clock()
    cost = op.bytes
    w = np.zeros_like(b)
    scale = np.linalg.norm(b)
    require(scale>0,"nonzero target")
    r = b.copy()
    p = pre(r)
    rho = r@p
    rows = []
    observations = {}
    for step in range(1,max(steps)+1):
        q = op(p)
        pq = p@q
        require(pq>0 and rho>0,"nonpositive curvature")
        alpha = rho/pq
        w += alpha*p
        r -= alpha*q
        rel = float(np.linalg.norm(r)/scale)
        done = rel<1e-11
        if step in steps or done:
            rows.append(dict(step=step,bytes=op.bytes-cost+op.start_bytes,
                             recursive_relative=rel,weights=w.copy()))
            observations[str(step)] = clock()-timer
        if done or step==max(steps):
            break
        z = pre(r)
        next_rho = r@z
        p = z+(next_rho/rho)*p
        rho = next_rho
    times["cumulative"] = observations
    return rows
