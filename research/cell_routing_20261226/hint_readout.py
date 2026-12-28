"""Support-only estimates for an imbalanced menu with a shared abstention rule."""
import numpy as np

from massive_panel import require
from pooled_edit import Pooled,collect
from wide_edit import unit,validate


def prior(s):
    # Unbiased per-class squared mean from distinct draws of unit vectors.
    counts=s.counts
    keep=counts>=2
    require(keep.any(),"no within-class pairs")
    n=counts[keep].astype(np.float64)
    t=s.total[keep]
    raw=float((((t*t).sum(1)-n)/(n*(n-1))).mean())
    return min(1.,max(0.,raw))


def oas(g,m):
    d=len(g)
    require(m>0 and d>1 and g.shape==(d,d) and np.isfinite(g).all(),"scatter")
    t=float(np.trace(g))
    if t<=1.e-12:
        return 1.,np.eye(d)
    z=float((g*g).sum())
    denominator=(m+1.-2./d)*(z-t*t/d)
    rho=1. if denominator<=0 else min(1.,((1.-2./d)*z+t*t)/denominator)
    return rho,(1.-rho)*g+rho*t/d*np.eye(d)


def parts(u,y,p):
    validate(u,y,p)
    s=collect(u,y,p)
    k,d=p.shape
    require(np.min(s.counts)>0 and len(u)>k,"incomplete menu")
    r=prior(s)
    a=float(np.mean((p*s.total).sum(1)/s.counts))
    a=min(1.,max(0.,a))
    beta=a*(1.-r)/max(1./d,r-a*a)
    g=s.matrix("within")
    rho,precision_input=oas(g,len(u)-k)
    return s,g,precision_input,dict(r=r,a=a,beta=beta,rho=rho)


def model(p,s,operator,beta):
    w=np.linalg.solve(operator,(s.total+beta*p).T).T
    return Pooled(p,s.counts,unit(w))


def fit(u,y,p):
    s,_,operator,meta=parts(u,y,p)
    return model(p,s,operator,meta["beta"])


def variants(u,y,p,x):
    s,g,operator,meta=parts(u,y,p)
    out={}
    for name,op,beta in (("adaptive",operator,meta["beta"]),("name_only",g+np.eye(len(g)),meta["beta"]),
                         ("cov_only",operator,.5)):
        out[name]=model(p,s,op,beta).act(x)
    return out,meta


def abstain_calibration(raw,y,groups):
    """Calibrate one detector using leave-text-out and leave-intent-out matches."""
    n=len(raw)
    require(raw.ndim==2 and y.shape==groups.shape==(n,),"support")
    x=unit(raw)
    g=x@x.T
    g[groups[:,None]==groups[None,:]]=-np.inf
    known=g.max(1)
    g[y[:,None]==y[None,:]]=-np.inf
    other=g.max(1)
    require(np.isfinite(other).all(),"no other action")
    good,novel=map(np.sort,(known,other))
    cuts=np.unique(np.r_[known,other])
    hits=n-np.searchsorted(good,cuts)
    rejected=np.searchsorted(novel,cuts)
    # Maximize balanced proxy accuracy. At equal accuracy prefer fewer
    # accepted unknowns, then a larger threshold.
    feasible=np.flatnonzero(hits*5>=n*4)
    i=max(feasible,key=lambda i:(hits[i]+rejected[i],rejected[i],cuts[i]))
    return dict(threshold=float(cuts[i]),train=n,accepted=int(hits[i]),rejected=int(rejected[i]))


def accept(raw,test,threshold):
    return (unit(test)@unit(raw).T).max(1)>=threshold
