"""Independent prefix computation over the real model and integer recurrence checks."""
import math

import numpy as np
from scipy.linalg import expm
from scipy.special import expit
from bridge import Q,check
from tools.hcsn.renewal_theorem_20261228 import flow


def previous(v, init):
    return np.concatenate([init[None], v[:-1]], axis=0)


def prefix(coeff, rb, ra, initial):
    """Hillis-Steele inclusive scan of affine triangular maps in F64."""
    db, da, g = coeff
    step = 1
    while step < len(db):
        a,b = slice(step,None),slice(None,-step)
        def join(h, tail):
            return np.concatenate((h[:step],tail))
        db,g,rb,da,ra = (join(db,db[a]*db[b]),join(g,db[a]*g[b]+g[a]*da[b]),
                         join(rb,db[a]*rb[b]+g[a]*ra[b]+rb[a]),
                         join(da,da[a]*da[b]),join(ra,da[a]*ra[b]+ra[a]))
        step *= 2
    return db*initial[:,0]+g*initial[:,1]+rb, da*initial[:,1]+ra


def projection(b, db, gate, direction):
    s = expit(gate)
    return 6*(b-.375)*s, 6*(db*s+(b-.375)*s*(1-s)*direction)


def oracle(x, initial):
    d,t,k,ud,ut,ug = np.moveaxis(x,2,0)
    rhs, A, _, _ = flow.step(d,t,(0.,0.))
    b,a = prefix(A,*rhs,initial)
    old = (previous(b,initial[:,0]), previous(a,initial[:,1]))
    _, _, D,T = flow.step(d,t,old)
    f = [u*ud+v*ut for u,v in zip(D,T)]
    sb,sa = prefix(A,*f,initial[:,2:])
    m,dm = projection(b,sb,k,ug)
    return np.stack([b,a,sb,sa,m,dm],axis=-1)


def local_residual(x, initial, current):
    d,t,k,ud,ut,ug = np.moveaxis(x,2,0)
    prior = previous(current[:,:,:4],initial)
    b,a,sb,sa = np.moveaxis(prior,2,0)
    vals, (db,da,g), D,T = flow.step(d,t,(b,a))
    fb,fa = [u*ud+v*ut for u,v in zip(D,T)]
    approx = np.stack([*vals,db*sb+g*sa+fb,da*sa+fa],axis=-1)
    state = np.max(abs(approx-current[:,:,:4]),axis=(0,1))
    mix = projection(current[:,:,0],current[:,:,2],k,ug)
    return np.r_[state,np.max(abs(np.stack(mix,axis=-1)-current[:,:,4:6]),axis=(0,1))]


def propagated_bound(initial, residual, *, scaled=False):
    carry = max(initial[:2].max(),residual[:2].max()/(1-flow.Q))
    coupling = .563 if scaled else .14/(1-flow.Q)
    tangent = max(initial[2:].max(),residual[2:4].max()/(1-flow.Q)+coupling*carry)
    return np.array([carry,carry,tangent,tangent,
                     residual[4]+6*carry,residual[5]+6*(tangent+carry/32)])


def integer_check(raw, initial):
    prev = previous(raw[:,:,:4],np.rint(initial*Q).astype(np.int64))
    b,a,sb,sa = np.moveaxis(prev,2,0)
    v, p, dp, db, g, rb, da, ra, fb, fa = np.moveaxis(raw[:,:,6:],2,0)
    check(all(y.min()>=0 and y.max()<=Q for y in (db,g,rb,da,ra)) and
          max((db+g+rb).max(),(da+ra).max())<=Q and
          max((db+g).max(),da.max())<=122*Q//125, 'coefficient bounds')
    check(v.min()>=-Q//4 and v.max()<=3*Q//4,'blend interval')
    def mul(x,y):
        return (x*y + Q//2)//Q
    nxt = [mul(db,b)+mul(g,a)+rb, mul(da,a)+ra,
           mul(db,sb)+mul(g,sa)+fb, mul(da,sa)+fa]
    check(all(np.array_equal(raw[:,:,j],z) for j,z in enumerate(nxt)), 'integer update')
    def div(x,n):
        return np.sign(x)*(np.abs(x)//n)
    R,U = Q,0
    for n in range(20,1,-1):
        R,U = Q-div(mul(R,v),n), -div(R+mul(U,v),n)
    check(np.array_equal(R,p) and np.array_equal(U,dp),'integer P19')
    pp,ss = flow.blend(v/Q)
    return [float(abs(p/Q-pp).max()),float(abs(dp/Q-ss).max())]


def independent(x, initial, sign):
    """Finite-difference path uses the augmented exponential, not flow.py."""
    controls = x[:,:,:3]+sign*x[:,:,3:]
    u = np.column_stack([initial[:,:2]+sign*initial[:,2:], np.ones(len(initial))])
    result = []
    for row in controls:
        for i,(d,t,k) in enumerate(row):
            w = .825-d
            y = max(w,0.)
            z = math.exp(-y)
            c = 1-32375/22266*z+469/2474*z**3+(2944/11133+640/3711*y)*z**4
            p = (1+3*y)*math.exp(-3*y)
            h = (.625+.5*y)*math.exp(-2*y) if w >= 0 else 1-.375*math.exp(2*w)
            op = np.array([[-.75,.1875*h,3*(3*c+9*p)/64],[0.,-.5-h,.5],[0.,0.,0.]])
            u[i] = expm((.05+.95*expit(t))*op)@u[i]
        result.append(np.column_stack((u[:,:2],6*(u[:,0]-.375)*expit(row[:,2]))))
    return np.stack(result)
