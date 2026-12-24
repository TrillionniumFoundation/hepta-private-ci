"""Exact reweighting thresholds on a fixed set of observed people."""
import numpy as np
from resource_opt import require,aggregate


def radius(margin):
    # The infimum is unattainable if even the worst person is strictly positive.
    s=np.sort(np.asarray(margin,dtype=float))
    n=len(s)
    left=s.mean()
    if left<=0:
        return 0.
    if s[0]>0:
        return None
    moved=0.
    for val in s[:0:-1]:
        gain=val-s[0]
        if gain<=0.:
            continue
        if left<=gain/n:
            return float(moved+left/gain)
        moved+=1./n
        left-=gain/n
    require(abs(left)<1.e-12,'threshold')
    return float(moved)


def checked(d):
    thresholds=[radius(c) for c in d.T]
    vals=[r for r in thresholds if r is not None]
    return dict(component=thresholds,joint=min(vals) if vals else None)


def stability(person,t,x,baseline=None):
    _,_,_,q,_,v=t.assess(x)
    _,_,_,b,_,u=t.assess(t.anchor if baseline is None else baseline)
    rows=np.c_[q-b,np.exp(-v)*np.expm1(v-u)]
    people=np.unique(person)
    individual=np.stack([rows[person==i].mean(0) for i in people])
    result=checked(individual)
    def gain(keep):
        w=t.w[keep]/t.w[keep].sum()
        ce=aggregate(v[keep],w,1.)[0]-aggregate(u[keep],w,1.)[0]
        return np.r_[w@(q[keep]-b[keep]),ce]
    base=gain(np.ones(len(person),bool))
    drop=np.stack([gain(person!=j) for j in people])
    equivalent=np.log1p(individual[:,-1].mean()/(t.w@np.exp(-v)))
    require(abs(base[4]-equivalent)<1.e-12 and
            abs(base[:4]-individual[:,:4].mean(0)).max()<1.e-12,'transform')
    result.update(delta=base.tolist(),minimum=drop.min(0).tolist(),maximum=drop.max(0).tolist(),
                  deleted_success=int((drop.min(1)>1.e-10).sum()),
                  individual_success=int((individual.min(1)>1.e-10).sum()),
                  wins=(individual>1.e-10).sum(0).tolist(),losses=(individual< -1.e-10).sum(0).tolist())
    return result
