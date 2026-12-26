"""Derive exact linear predicates from the registered binary designs."""
import numpy as np
import sympy as sym

from transfer_domain.recursive.integer import exact
from .check import require


def canonical(m):
    require(m.dtype==np.int64 and m.ndim==2 and m.shape[0]==65,"basis format")
    a,pivots = sym.Matrix(m.T.tolist()).rref()
    rows = a[:len(pivots),:]
    require(all(c in (-1,0,1) for c in rows),"profile changed")
    return np.asarray(rows.tolist(),dtype=np.int64).reshape(-1,65).T.copy()


def simplify(source,first,cold,warm):
    unit = np.eye(65,dtype=np.int64)
    parent = canonical(source)
    require(np.array_equal(parent,canonical(np.c_[source,unit[:,23]-unit[:,64]])),
            "no-user condition")
    joint = canonical(np.c_[first,warm])
    combined = canonical(np.c_[joint,source])
    require(np.array_equal(combined,canonical(np.c_[joint,unit[:,[55,63]]])),
            "other-verb condition")
    single = [canonical(np.c_[joint,unit[:,j]]).shape[1] for j in [55,63]]
    return canonical(cold),joint,dict(parent=parent.shape[1],joint=joint.shape[1],
                combined=combined.shape[1],individual=single,cold=canonical(cold).shape[1])


def reduce(anchor,chunks,pool):
    old = exact(anchor)[0]
    first = exact(np.vstack([x for x,y in chunks]))[0]
    return simplify(old,first,pool[0].null,pool[1].null)


def evaluate(x,cold,warm):
    require(x.ndim==2 and x.shape[1]==65 and np.isin(x,[0,1]).all() and
            (x[:,64]==1).all(),"binary rows with intercept")
    u = x[:,23]==1
    r = np.zeros(len(x),dtype=np.int64)
    r[~u&~(x@cold!=0).any(axis=1)] = 1
    r[u&((x[:,55]==1)|(x[:,63]==1))&~(x@warm!=0).any(axis=1)] = 2
    return r
