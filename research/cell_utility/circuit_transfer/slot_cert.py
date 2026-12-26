"""A posteriori rational bound for the exact softened edit on binary64 feature rows."""
from fractions import Fraction as F
from hashlib import sha256
import json
from math import lcm,isqrt
from pathlib import Path
import sys
import time

import numpy as np

import slot_fast as active
import slot_fit as s
from slot_fit import check

N = 10_000_000


def dyadic(a):
    check(a.dtype==np.float64 and np.isfinite(a).all(),"binary64 required")
    parts = [float(v).as_integer_ratio() for v in a.flat]
    q = max((j for i,j in parts),default=1)
    return np.array([i*(q//j) for i,j in parts],dtype=object).reshape(a.shape),q


def norm(a):
    return sum(v*v for v in a.flat)


def upper_sqrt(v):
    check(v>=0,"negative radicand")
    scale = 10**24
    n = v.numerator*scale*scale
    d = v.denominator
    lo = isqrt(n//d)
    return F(lo+int(lo*lo*d<n),scale)


def stamp(value):
    return sha256(str(value).encode()).hexdigest()


def certificate(x,h,u,winners,d,y,n,reg,margin):
    """No solver Gram, logits, gap or denominator are used as proof inputs."""
    check(np.min(y)>=0 and not y[np.arange(len(x)),winners].any(),"nonnegative dual")
    check(n>0 and len(x)>n and reg>0 and margin>0,"partition")
    I,J = np.nonzero(y)
    X,sx = dyadic(x)
    H,sh = dyadic(h)
    U,su = dyadic(u)
    W,sw = dyadic(d)
    Y,sy = dyadic(y[I,J])
    Z = X[n:]
    m,l = Z.shape
    rho = F(str(reg))
    penalty = rho*F(norm(Z),m*l*sx*sx)
    check(penalty>0,"coercivity")
    update = X@W
    base = lcm(sx*sw,2*sh)
    adj = H*(base//sh)
    adj[n:] //= 2
    # r = margin - (h + XW) dot (u_w - u_j); old rows use h/2, margin 0.
    logits = (adj+update*(base//(sx*sw)))@U.T
    scale = base*su
    chosen = np.arange(len(x)),winners
    old = H[n:]@U.T
    check(all(old[k,winners[n+k]]==max(row) for k,row in enumerate(old)),"anchor")
    r = logits-logits[chosen][:,None]
    offset = F(str(margin))*scale
    check(offset.denominator==1,"margin denominator")
    r[:n] += offset.numerator
    r[chosen] = 0
    positives = [v for v in r.flat if v>0]
    h2 = F(sum(k*k for k in positives),scale*scale)
    y2 = F(norm(Y),sy*sy)
    yr = F(sum(v*g for v,g in zip(Y,r[I,J])),sy*scale)
    comp = N*h2/2-yr+y2/(2*N)
    check(comp>=0,"complementarity")
    # G W - A^T y. Only positive dual entries contribute.
    v = Z.T@update[n:]
    sv = m*sx*sx*sw
    terms = Y[:,None]*(U[winners[I]]-U[J])
    linear = X[I].T@terms
    sl = sx*su*sy
    sc = lcm(sv,penalty.denominator*sw,sl)
    derivative = (v*(sc//sv)+W*(penalty.numerator*(sc//(penalty.denominator*sw)))
                  -linear*(sc//sl))
    station = F(norm(derivative),sc*sc)/(2*penalty)
    primal = (F(norm(update[n:]),m*(sx*sw)**2)+penalty*F(norm(W),sw*sw)+N*h2)/2
    gap = station+comp
    distance = upper_sqrt(2*gap/penalty)
    check(primal>=0 and gap>=0 and distance**2*penalty>=2*gap,"distance")
    return dict(primal=str(primal),lower=str(primal-gap),penalty=str(penalty),
                distance=str(distance),gap=str(gap),complementarity=str(comp),station=str(station),
                violation=str(F(max(positives,default=0),scale)),deficient=len(positives),
                active=len(I),residual_ids=[stamp(primal),stamp(gap)])


def one(e,a,z,idx):
    reg,margin = s.MENU["cone"][idx]
    x,g,w,b = active.problem(e,a,z,reg,margin)
    bag = []
    delta,info = active.solve(x,g,e.u,w,b,witness=bag.append)
    start = time.process_time_ns()
    record = certificate(x,np.vstack((a.h,z.h)),e.u,w,delta,bag[0],len(a.y),reg,margin)
    elapsed = time.process_time_ns()-start
    return dict(idx=idx,matrix=s.p.digest(e.w+e.materialize(delta)),cpu_ns=elapsed,
                raw=s.p.digest(delta),witness=s.p.digest(bag[0]),proof=record)


def run(root):
    e = s.h.Engine(root)
    out = {}
    for tag in (False,True):
        a,z = s.train(e,tag)
        items = []
        for idx in range(8):
            r = one(e,a,z,idx)
            q = r["proof"]
            print(int(tag),idx,float(F(q["gap"])),float(F(q["distance"])),q["deficient"],
                  file=sys.stderr,flush=True)
            items.append(r)
        out[str(int(tag))] = items
    return out


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
