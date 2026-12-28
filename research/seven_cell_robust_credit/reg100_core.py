"""Recover codes from a checked parent and constrain signs rather than exact logits."""
from copy import deepcopy
from hashlib import sha256
from time import process_time_ns as now
import numpy as np
from scipy.optimize import minimize
from reg93_memory import canonical,key_digest,finish
from reg98_core import sample,matrix,output,state,BITS
from lineage_source import check

OLD=range(20259,20387)
NEW=range(20387,20515)
STEPS=range(24,129,8)
TAG="v6-code-margin"
LEVEL=np.arctanh(.5)


def series(seed):
    factors=np.random.default_rng(seed).integers(1,9,size=128)
    data=[(f"project-{seed}/entity-{sha256(f'{seed}:{i}'.encode()).hexdigest()[:12]}",
          dict(factor=int(v),label=f"group-{int(v)}"),f"semantic-{seed}-{i}") for i,v in enumerate(factors)]
    check(data[:66]==sample(seed))
    return data


def context(c,batch,convert):
    check(c.hidden==8 and c.dimension==64 and c.kind=="semantic" and 2<=len(c.catalog)<=8)
    check(c.calibration is None and c.threshold==.5 and c.acceptance_enabled)
    added={key_digest(k):[s] for k,y,s in batch}
    ids=[s for k,y,s in batch]
    check(len(added)==len(set(ids))==len(batch)>0)
    check(all(isinstance(s,str) and 0<len(s)<=256 and not s.startswith("unbound:") for s in ids))
    check(all(len(canonical(y))<=8192 for k,y,s in batch))
    if convert:
        check(c.supports==added and c.lineage_sources==sorted(ids))
        check(all(y in c.catalog for k,y,s in batch))
        old=[]
    else:
        check(c.training_receipt["kind"]==TAG and c.training_receipt["state"]==state(c))
        check(np.array_equal(c.B,output(len(c.catalog))) and not np.any(c.b))
        check(set(c.supports).isdisjoint(added) and set(c.lineage_sources).isdisjoint(ids))
        old=sorted(c.supports)
    x=matrix(old+list(added))
    w=np.vstack((c.A,c.a))[:,:3].astype(np.float64)
    z=x@w
    signs=np.sign(z)
    if old:
        check(np.min(np.abs(z[:len(old)]))>=.5)
        idx=(signs[:len(old)]>0)@np.array([1,2,4])
        check(np.max(idx)<len(c.catalog))
    out=deepcopy(c)
    out.supports.update(added)
    out.lineage_sources=sorted(set(ids).union(c.lineage_sources))
    for i,(k,value,source) in enumerate(batch,len(old)):
        if value not in out.catalog:
            out.catalog.append(deepcopy(value))
        check(len(out.catalog)<=8)
        signs[i]=BITS[out.catalog.index(value)]
    check(np.min(abs(signs))==1)
    return out,x,w,signs


def solve(x,w,signs):
    need=LEVEL-signs*(x@w)

    def fun(z):
        u=z.reshape(signs.shape)
        delta=x.T@(signs*u)
        value=.5*np.sum(delta*delta)-np.sum(need*u)
        gradient=signs*(x@delta)-need
        return value,gradient.ravel()

    with np.errstate(over="raise",invalid="raise"):
        fit=minimize(fun,np.zeros(signs.size),method="L-BFGS-B",jac=True,bounds=[(0,None)]*signs.size,
                     options=dict(maxiter=256,ftol=1.e-12,gtol=1.e-8))
    check(fit.nit<=256 and np.min(fit.x)>=0)
    delta=x.T@(signs*fit.x.reshape(signs.shape))
    return delta,int(fit.nit),int(fit.status)


def adapt(parent,incoming,seed,convert=False):
    clock=now()
    c,x,w,signs=context(parent,incoming,convert)
    try:
        delta,it,status=solve(x,w,signs)
    except FloatingPointError:
        return None,["numeric"]
    size=float(np.linalg.norm(delta))
    if not np.isfinite(size) or size>1.e6:
        return None,["overflow",it,status]
    fitted=(w+delta).astype(np.float32)
    radius=float(np.linalg.norm(fitted-w))
    low=float(np.min(signs*(x@fitted)))
    meta=[it,status,round(radius*1.e6),round(low*1.e6)]
    if radius>100.:
        return None,["norm",*meta]
    if low<.5:
        return None,["margin",*meta]
    c.A[:,:3],c.a[:3]=fitted[:-1],fitted[-1]
    c.B,c.b=output(len(c.catalog)),np.zeros(len(c.catalog))
    c=finish(c,incoming,seed,parent,parent.parameters_digest(),TAG,it,len(incoming),clock)
    c.training_receipt.update(state=state(c),constraints=len(x),rows=len(x),conversion=convert,
                               append_only=not convert)
    return c,["ok",*meta]
