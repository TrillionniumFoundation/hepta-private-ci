"""Rank-checked addressed appends for a V6 experiment. No old target map on append."""
from copy import deepcopy
from hashlib import sha256,shake_256
from time import process_time_ns as now
import numpy as np
from reg93_memory import key_digest,canonical,rows,finish
from lineage_source import check,digest

KNOWN=(20172,20175,20219,20255)
FRESH=range(20259,20387)
STAGES=(24,32,40,48,56,64)
BITS=np.array([[2*((j>>k)&1)-1 for k in range(3)] for j in range(8)],dtype=np.float64)
TARGET=np.arctanh(.5)*BITS
TAG="v6-three-column-append"


def sample(seed):
    rng=np.random.default_rng(seed)
    factors=rng.integers(1,9,size=66)
    items=[(f"project-{seed}/entity-{sha256(f'{seed}:{i}'.encode()).hexdigest()[:12]}",
            dict(factor=int(v),label=f"group-{int(v)}"),f"semantic-{seed}-{i}") for i,v in enumerate(factors)]
    check(items[:40]==rows(seed))
    return items


def matrix(addresses):
    raw=b"".join(shake_256(bytes.fromhex(x)).digest(64) for x in addresses)
    x=np.frombuffer(raw,dtype=np.uint8).reshape(-1,64).astype(np.float64)
    return np.column_stack(((x-127.5)/73.9002706355/np.sqrt(64),np.ones(len(x))))


def output(n):
    check(2<=n<=8)
    b=np.zeros((8,n))
    b[:3]=4*BITS[:n].T
    return b


def update(parent,incoming,seed,convert=False):
    clock=now()
    check(parent.kind=="semantic" and parent.hidden==8 and parent.dimension==64)
    check(parent.threshold==.5 and parent.calibration is None and parent.acceptance_enabled)
    check(bool(incoming) and 2<=len(parent.catalog)<=8)
    previous=parent.parameters_digest()
    current={key_digest(k):[s] for k,v,s in incoming}
    sources=[s for k,v,s in incoming]
    check(len(current)==len(incoming)==len(set(sources)))
    check(all(isinstance(s,str) and 0<len(s)<=256 and not s.startswith("unbound:") for s in sources))
    check(all(len(canonical(v))<=8192 for k,v,s in incoming))
    if convert:
        check(parent.supports==current and parent.lineage_sources==sorted(sources))
        check(all(v in parent.catalog for k,v,s in incoming))
        old=[]
    else:
        check(parent.training_receipt["kind"]==TAG)
        check(parent.training_receipt["state"]==state(parent))
        check(np.array_equal(parent.B,output(len(parent.catalog))) and not np.any(parent.b))
        check(not set(parent.supports).intersection(current))
        check(not set(parent.lineage_sources).intersection(sources))
        old=sorted(parent.supports)
    if len(old)+len(current)>65:
        return None,dict(reason="capacity")
    c=deepcopy(parent)
    c.supports.update(current)
    c.lineage_sources=sorted(set(sources).union(c.lineage_sources))
    for k,v,s in incoming:
        if v not in c.catalog:
            c.catalog.append(deepcopy(v))
    if len(c.catalog)>8:
        return None,dict(reason="catalog")
    x=matrix(old+list(current))
    w=np.vstack((c.A,c.a))[:,:3].astype(np.float64)
    idx=[c.catalog.index(v) for k,v,s in incoming]
    z=x@w
    desired=z.copy()
    desired[len(old):]=TARGET[idx]
    change,_,rank,sigma=np.linalg.lstsq(x,desired-z,rcond=1.e-12)
    if rank!=len(x):
        return None,dict(reason="rank")
    fitted=(w+change).astype(np.float32)
    residual=float(abs(x@fitted-desired).max())
    if not np.isfinite(residual) or residual>1.e-3:
        return None,dict(reason="rounding")
    c.A[:,:3],c.a[:3]=fitted[:-1],fitted[-1]
    c.B,c.b=output(len(c.catalog)),np.zeros(len(c.catalog))
    c=finish(c,incoming,seed,parent,previous,TAG,1,len(incoming),clock)
    c.training_receipt.update(rows=len(c.supports),conversion=convert,constraints=len(x),
                               state=state(c),append_only=not convert)
    return c,dict(rank=int(rank),sigma=round(float(sigma[-1])*1.e9),err=round(residual*1.e9),
                  delta=round(float(np.linalg.norm(change))*1.e6))


def state(c):
    return digest([c.parameters_digest(),c.catalog,c.supports,c.lineage_sources])
