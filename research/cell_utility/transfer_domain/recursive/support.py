"""Choose between frozen binary readouts on row support, without source or target tags."""
from dataclasses import dataclass

import numpy as np
from hia_online.speed import chol
from .fit import EYE,TAU,quant,require
from .integer import exact
from prefix import Q


def outside(x,basis):
    return (x@basis!=0).any(axis=1)


@dataclass(frozen=True)
class Model:
    null: np.ndarray
    anchored: np.ndarray
    plain: np.ndarray
    count: int


def train(x,y,anchor,parent):
    if not len(x):
        return Model(np.eye(65,dtype=np.int64),parent,parent,0)
    require(y.shape==(len(x),2) and parent.shape==(65,2),"shapes")
    a = x.astype(float)
    h = a.T@a
    b = a.T@y
    g = anchor.T@anchor
    def fit(tau):
        penalty = 4*EYE+tau*g
        return quant(chol(h+penalty,b+penalty@(parent/Q)))
    return Model(exact(x)[0],fit(TAU),fit(0),len(x))


def experts(x,y,anchor,parent):
    return [train(x[x[:,23]==u],y[x[:,23]==u],anchor,parent) for u in (0,1)]


def apply(x,parent,old_basis,target_basis,adapt,known,trained,all_rows):
    parent_score = x@parent
    adapted = x@adapt
    old_bad = outside(x,old_basis)
    dest_ok = ~outside(x,target_basis)
    seen = x[:,23]==1
    exact_match = np.array([row.tobytes() in known for row in x])
    require(not (exact_match&~dest_ok).any(),"unsupported known target")
    def choose(active,proposed):
        return np.where(active[:,None],proposed,parent_score),active
    out = dict(source=(parent_score,np.zeros(len(x),dtype=bool)),
               span=choose(old_bad,adapted),
               bilateral=choose(old_bad&dest_ok,adapted),
               user=choose(old_bad&seen,adapted),
               lookup=choose(old_bad&exact_match,adapted))
    for label,pool in (("success",trained),("all",all_rows)):
        allowed = np.zeros(len(x),dtype=bool)
        anchored = parent_score.copy()
        plain = parent_score.copy()
        active = np.zeros(len(x),dtype=bool)
        for i,model in enumerate(pool):
            ii = x[:,23]==i
            if not model.count:
                continue
            active[ii] = True
            allowed[ii] = ~outside(x[ii],model.null)
            anchored[ii] = x[ii]@model.anchored
            plain[ii] = x[ii]@model.plain
        out[label] = choose(old_bad&allowed,anchored)
        if label=="success":
            out["plain"] = choose(old_bad&allowed,plain)
            out["hybrid"] = choose(old_bad&np.where(seen,dest_ok,allowed),
                                   np.where(seen[:,None],adapted,anchored))
            out["only"] = choose(active,anchored)
    out["tool"] = (np.tile([0,Q],(len(x),1)),np.zeros(len(x),dtype=bool))
    return out
