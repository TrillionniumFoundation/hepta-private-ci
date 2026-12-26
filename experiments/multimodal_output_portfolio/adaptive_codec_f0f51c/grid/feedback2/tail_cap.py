"""Bound hindsight improvements in empirical lower-tail utility over five probabilities."""

import json

import numpy as np

import conditional_eval
import conditional_tail as fit
import exhaustive


def curves(data,mode):
    if mode=="sample":
        return [(fit.resample(),np.ones(fit.N,np.int64))]
    return exhaustive.blocks(12,16384)


def bound(data,mode,x):
    parts=[]
    for m,w in curves(data,mode):
        v,g=fit.Curves(data,m).value(x)
        parts.append((v,g,w))
    y=np.concatenate([p[0] for p in parts])
    D=np.vstack([p[1] for p in parts])
    w=np.concatenate([p[2] for p in parts])
    total=int(w.sum())
    if total!=(fit.N if mode=="sample" else 12**12):
        raise ArithmeticError("weight")
    ids=np.argsort(y,kind="stable")
    c=20*w[ids]
    use=np.clip(total-np.cumsum(c)+c,0,c)
    if use.sum()!=total:
        raise ArithmeticError("tail")
    weights=use/total
    gradient=weights@D[ids]
    value=float(weights@y[ids])
    intercept=value-gradient@x
    upper=intercept+np.maximum(gradient,0).sum()
    grouped=[float(gradient[[0,2,4]].sum()),float(gradient[[1,3]].sum())]
    if not np.isfinite([value,upper,intercept,*gradient]).all() or intercept< -1.e-13 or upper<value-1.e-13:
        raise ArithmeticError("support")
    # An even sharper upper bound through zero: keep the selected tail weights
    # but evaluate the weighted derivative at the zero policy. The tangent to
    # that weighted mean majorizes the lower tail at every point of the box.
    cursor=0
    origin=np.zeros(5)
    shares=np.zeros(len(y))
    shares[ids]=weights
    for m,w in curves(data,mode):
        chunk=shares[cursor:cursor+len(m)]
        idx=chunk>0
        if idx.any():
            _,g=fit.Curves(data,m[idx]).value(np.zeros(5))
            origin+=chunk[idx]@g
        cursor+=len(m)
    if cursor!=len(y):
        raise ArithmeticError("alignment")
    a,b=float(origin[[0,2,4]].sum()),float(origin[[1,3]].sum())
    return dict(x=x.tolist(),value=value,gradient=gradient.tolist(),upper=float(upper),
                intercept=float(intercept),grouped=grouped,origin=origin.tolist(),shared=[a,b],
                shared_upper=max(0.,a)+max(0.,b),origin_upper=float(np.maximum(0,origin).sum()))


def run(mode):
    data=fit.table("remaining",conditional_eval.LAST)
    K=bound(data,mode,np.array([1.,0.,1.,0.,1.]))
    E=bound(data,mode,np.array([1.,0.,0.,0.,0.]))
    lower=max(0.,K["value"],E["value"])
    upper=min(min(z["upper"],z["origin_upper"]) for z in (E,K))
    shared=min(z["shared_upper"] for z in (E,K))
    if upper<lower-1.e-13:
        raise ArithmeticError("bracket")
    return dict(K=K,E=E,lower=lower,upper=upper,shared_upper=shared)


if __name__=="__main__":
    print(json.dumps(dict(panel=conditional_eval.LAST,sample=run("sample"),law=run("law")),
                     sort_keys=True,indent=2,allow_nan=False))
