"""KL(p||q) projection onto the cone of possible answers with a fixed logit margin."""
from math import exp,log
import numpy as np


def project(row,target,margin=1.0):
    z = np.asarray(row,dtype=np.float64)
    if (z.ndim!=1 or len(z)<2 or not np.isfinite(z).all() or type(target) is not int or
            not 0<=target<len(z) or not 0<=margin<=80):
        raise ValueError("projection input")
    peak = float(z.max())
    values = np.exp(z-peak)
    if float(values.min())==0:
        raise ValueError("positive support required")
    own = float(values[target])
    c = exp(margin)
    values[target] = 0.
    a = own/c
    if a>=values.max():
        return z.copy(),0
    # Usually few constraints are active. Prove no omission with the smallest of the top k.
    size = min(8,len(z))
    while True:
        top = np.argpartition(values,-size)[-size:]
        top = top[np.argsort(-values[top])]
        total = own
        used = 0
        a = own/c
        for j in top:
            if values[j]<=a:
                break
            total += values[j]
            used += 1
            a = total/(c+used)
        if used<size:
            break
        size = min(len(z),2*size)
    out = z.copy()
    out[top[:used]] = peak+log(a)
    out[target] = peak+log(a)+margin
    return out,used
