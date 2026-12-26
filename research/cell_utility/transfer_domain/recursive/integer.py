"""Keep the deployed integer logits constant across all original anchor rows."""
from math import lcm
import numpy as np
import sympy as sym

from prefix import Q
from .fit import EYE,chol,quant,require


def exact(anchor):
    require(anchor.shape[1]==65 and np.isin(anchor,[0,1]).all(),"binary design")
    a = anchor.astype(np.int64)
    gram = sym.Matrix((a.T@a).tolist())
    basis = gram.nullspace()
    raw,den = [],[]
    for col in basis:
        divisor = lcm(*(int(sym.denom(x)) for x in col))
        den.append(divisor)
        raw.append([int(x*divisor) for x in col])
    require(len(raw)>0 and max(abs(i) for c in raw for i in c)<2**40,"limit")
    m = np.asarray(raw,dtype=np.int64).T
    require(not (a@m).any(),"inexact basis")
    return m,den


def path(anchor,parent,chunks,m,probes):
    a = anchor.astype(np.int64)
    h = 4*EYE
    b = np.zeros_like(parent,dtype=float)
    p = parent/Q
    states = [parent]
    drift = []
    bound = int(abs(m).sum())
    aliases = probes@m
    rowbound = int(abs(aliases).sum(axis=1).max())
    for x,y in chunks:
        h += x.T@x
        b += x.T@(y-x@p)
        c = chol(m.T@h@m,m.T@b)
        z = np.rint(c*Q)
        require(np.isfinite(z).all() and int(abs(z).max())*bound<2**61,"basis accumulation")
        offset = m@z.astype(np.int64)
        w = parent+offset
        require(abs(w).max()<=8*Q and not (a@offset).any(),"old scores or range")
        remaining = abs(aliases@(z-c*Q))
        require((2*remaining<=abs(aliases).sum(axis=1)[:,None]+1e-7).all(),"score bound")
        naive = quant(p+m@c)
        states.append(w)
        drift.append(dict(error=float(remaining.max()),changed=int((w!=naive).sum()),
            broken=int(((a@(naive-parent))!=0).any(axis=1).sum())))
    return np.stack(states),dict(prefixes=drift,twice_bound=bound,twice_sample=rowbound,
                                 cells=m.size,nonzero=int(np.count_nonzero(m)))


def gates(x,domain,anchor,m):
    keys = {r.tobytes() for r in anchor}
    seen = np.array([r.tobytes() in keys for r in x])
    active = (x@m!=0).any(axis=1)
    require(not (seen&active).any(),"row in both sets")
    return dict(known=np.full(len(x),domain),span=active,membership=~seen)
