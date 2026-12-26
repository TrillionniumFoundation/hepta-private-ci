"""An attainable upper certificate for the binary32 projected scores."""
from fractions import Fraction as F
from functools import lru_cache
import numpy as np
from ..witness.lower import bounds,CAP,BASE,SCALE


@lru_cache(maxsize=1)
def arrays():
    u,v = bounds()
    return u,np.array(v+[0],dtype=np.int64)


def limits(row,peak):
    up,down = arrays()
    floor = np.floor(row*BASE).astype(np.int64)
    ceil = np.ceil(row*BASE).astype(np.int64)
    low = np.clip(int(peak*BASE//1)-ceil,0,CAP)
    high = np.clip(int(np.ceil(peak*BASE))-floor,0,CAP+1)
    return down[high],up[low]


def upper(row,out,t,intervals=limits):
    if not (row.shape==out.shape and row.ndim==1 and row.dtype==out.dtype==np.float32 and
            2<=len(row)<=100000 and type(t) is int and 0<=t<len(row) and
            bool((np.abs(row)<2**22).all()) and bool((np.abs(out)<2**22).all())):
        raise ValueError("logits")
    if F(float(out[t]))-F(float(np.delete(out,t).max()))<1:
        raise ValueError("target margin")
    x = row.astype(float)
    y = out.astype(float)
    peak = max(float(x.max()),float(y.max()))
    lower,high = intervals(x,peak)
    denom = int(lower.sum())
    if denom<=0:
        raise ValueError("upper bound unavailable")
    _,upper_out = intervals(y,peak)
    ratio = F(int(upper_out.sum()),denom)-1
    shift = 1<<24
    amount = 0
    for j in np.flatnonzero(x!=y):
        delta = int(np.ceil(x[j]*shift))-int(np.floor(y[j]*shift))
        amount += delta*int(high[j] if delta>=0 else lower[j])
    value = ratio+F(amount,shift*(denom if amount>=0 else int(high.sum())))
    if value<0:
        raise ArithmeticError("inconsistent bound")
    return -((-value*SCALE)//1)
