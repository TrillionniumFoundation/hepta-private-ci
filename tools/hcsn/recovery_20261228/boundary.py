"""Paired repository summaries. Hypothetical one-step intervention losses are bounded."""
from math import comb,log,sqrt
import numpy as np
from .advisory import check


def wait_terms(fail,warn,cost):
    a = warn.astype(float)
    return np.stack((a*fail,a,a*(1-fail),(1-a)*fail,cost*a+(1-a)*fail),axis=1)


def effects(fail,a,b,cost):
    z = a.astype(float)-b.astype(float)
    contrast = z*(fail-cost)
    # Gain relative to b. Both methods face the same missing pause outcome.
    return np.stack((contrast-np.maximum(z,0),contrast-np.minimum(z,0),
                     np.abs(z),z*fail,z),axis=1)


def by_repo(values,names):
    return np.stack([np.mean([v for v,repo in zip(values,names,strict=True) if repo==name],axis=0)
                     for name in sorted(set(names))])


def interval(d):
    """Assumptions for inferential bands are stated in FREEZE.md."""
    n = len(d)
    check(n>=6 and np.max(abs(d))<=1,"paired bound")
    values = np.sort(d)
    idx = max(j for j in range(n//2) if 2*sum(comb(n,k) for k in range(j+1))<=.05*2**n)
    width = sqrt(2*log(2*3/.05)/n)
    center = d.mean()
    return dict(delta=float(center),wins=int((d<0).sum()),ties=int((d==0).sum()),losses=int((d>0).sum()),
                worst_omit=float(((d.sum()-d)/(n-1)).max()),
                median95=[float(values[idx]),float(values[-idx-1])],
                family_mean95=[max(-1.,float(center-width)),min(1.,float(center+width))],
                mean95_radius=width)


def confidence(samples,replicates):
    out = interval(samples)
    av = samples[replicates].mean(axis=1)
    out["bootstrap95"] = np.quantile(av,[.025,.975]).tolist()
    return out


def band(p,f):
    # Midpoints do not enter error calculations.
    bounds = [0.,.05,.1,.2,.5,1.]
    indices = np.searchsorted(bounds[1:-1],p,side="right")
    return np.column_stack([np.bincount(indices,weights=x,minlength=5) for x in
                             (np.ones(len(p)),p,f)])/len(p)


def describe_bins(count):
    rows = []
    for n,score,label in count:
        rows.append(dict(mass=float(n),mean=None if not n else float(score/n),
                         rate=None if not n else float(label/n)))
    return dict(bins=rows,ece=float(abs(count[:,1]-count[:,2]).sum()))


def describe_wait(values,cost):
    tp,a,fp,fn,x = values
    return dict(cost=float(x),tp=float(tp),warnings=float(a),false=float(fp),misses=float(fn),
                max_fee=None if not a else float(tp/a),required_prevention=None if not tp else float(cost*a/tp))


def describe_effect(values):
    lo,hi,change,dtp,da = values
    check(lo<=hi+1.e-12 and abs((hi-lo)-change)<1.e-12,"sharp width")
    return dict(lower=float(lo),upper=float(hi),disagreement=float(change),delta_tp=float(dtp),delta_a=float(da))
