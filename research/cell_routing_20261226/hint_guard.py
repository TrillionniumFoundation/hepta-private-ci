"""Fit a common blended rejection rule without test prompts or outcomes."""
import numpy as np

from hint_readout import abstain_calibration
from massive_panel import require
from wide_edit import unit


def score(u,y,p,queries):
    # Cosine to a single exemplar can be strong even where the class mean
    # is unreliable. A class must be competitive on the average of both.
    k=len(p)
    require(y.shape==(len(u),) and k>=2 and set(y)<=set(range(k)),"support")
    sums=p.copy()
    np.add.at(sums,y,u)
    out=queries@unit(sums).T
    pairs=queries@u.T
    for c in range(k):
        col=y==c
        if col.any():
            out[:,c]=(out[:,c]+pairs[:,col].max(axis=1))/2
    # If a holdout group removes the last example, use the name only.
    return out


def proxy(raw,y,names,groups):
    require(len(y)==len(groups)==len(raw)>1 and len(names)>1,"groups")
    n=len(y)
    keep=np.zeros(n)
    novel=np.zeros(n)
    wrong=np.zeros(n,bool)
    ref=np.zeros((n,2))
    normalized=unit(raw)
    gram=normalized@normalized.T
    for group in np.unique(groups):
        rows=np.flatnonzero(groups==group)
        train=groups!=group
        require(train.any(),"one text")
        mean=raw[train].mean(axis=0)
        s=score(unit(raw[train]-mean),y[train],unit(names-mean),unit(raw[rows]-mean))
        for row,j in zip(s,rows,strict=True):
            rest=train&(y!=y[j])
            require(rest.any(),"no alternate intent")
            ref[j]=gram[j,train].max(),gram[j,rest].max()
            keep[j]=row.max()
            wrong[j]=row.argmax()!=y[j]
            novel[j]=np.delete(row,y[j]).max()
    # For the second score the true class is masked in the menu, but the
    # unsupervised training origin is frozen at its leave-text-out value.
    return keep,novel,wrong,ref


def cut(known,novel,wrong,ref,baseline):
    n=len(known)
    require(n>0 and novel.shape==known.shape==wrong.shape==(n,) and ref.shape==(n,2)
            and wrong.dtype==bool and np.isfinite(baseline)
            and all(np.isfinite(z).all() for z in (known,novel,ref)),"proxy")
    budget=int((ref[:,1]>=baseline).sum())
    errors=int((wrong&(ref[:,0]>=baseline)).sum())
    # Only known scores can increase the number of correct responses.
    # Test the empty set too. Ties prefer fewer unknowns and errors.
    candidates=np.r_[np.unique(known),np.nextafter(max(known.max(),novel.max()),np.inf)]
    best=None
    for v in candidates:
        a=int(((known>=v)&wrong).sum())
        b=int((novel>=v).sum())
        c=int(((known>=v)&~wrong).sum())
        if a<=errors and b<=budget:
            key=(c,-b,-a,float(v))
            if best is None or key>best:
                best=key
    right,b,a,t=best
    return dict(threshold=t,base=baseline,known=n,correct=right,errors=-a,false_calls=-b,
                old=dict(correct=int((ref[:,0]>=baseline).sum())-errors,
                         errors=errors,false_calls=budget))


def fit(raw,y,names,groups):
    base=abstain_calibration(raw,y,groups)["threshold"]
    return cut(*proxy(raw,y,names,groups),base)


def serve(raw,y,names,z,t):
    mu=raw.mean(axis=0)
    return score(unit(raw-mu),y,unit(names-mu),unit(z-mu)).max(axis=1)>=t
