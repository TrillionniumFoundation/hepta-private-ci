"""Certify per-row order from observed logits without asking for a reference top class."""
import numpy as np


def witness(raw,norm,scores,ids):
    if (raw.ndim!=2 or raw.dtype not in (np.float32,np.float64) or
            norm.shape!=(len(raw),1) or norm.dtype!=raw.dtype or
            scores.dtype!=np.float64 or scores.shape!=(len(raw),len(ids)) or
            len(ids)<2 or len(ids)!=len(set(ids)) or min(ids)<0 or max(ids)>=raw.shape[1] or
            not np.all(norm>0) or not all(np.isfinite(x).all() for x in (raw,norm,scores))):
        raise ValueError("invalid score panel")
    # A real product of two stored numbers is enclosed by adjacent binary64 values.
    with np.errstate(over="ignore",invalid="ignore"):
        def low(x):
            return np.nextafter(x,-np.inf)
        def high(x):
            return np.nextafter(x,np.inf)
        den = norm.astype(float)
        tops = np.partition(raw,-2,axis=1)[:,-2:].astype(float)
        gap = low(low(tops[:,1:]-tops[:,:1])*den).ravel()
        rescaled = raw[:,ids].astype(float)*den
        lower,upper = low(low(rescaled)-scores),high(high(rescaled)-scores)
        spread = high(upper.max(axis=1)-lower.min(axis=1))
        stable = (gap>spread)&np.isfinite(gap)&np.isfinite(spread)
    return stable&np.isin(raw.argmax(axis=1),ids)


def forward(x,s,table,params,run):
    _,z = run(x,s,params,True)
    norm = np.sqrt((z*z).mean(axis=1,keepdims=True)+1.e-5)
    return (z/norm)@table.T,norm
