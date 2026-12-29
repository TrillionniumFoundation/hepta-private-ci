"""Explicit F64 inverse-CDF rule, not a continuous-RNG exactness theorem."""
import math

def cdf(weights):
    if type(weights) is not tuple or len(weights) not in (2,3):
        raise TypeError("Explicit two- or three-bucket weights")
    if any(type(x) is not float or not math.isfinite(x) or x<0 for x in weights):
        raise ValueError("Finite nonnegative Python F64 weights")
    total=math.fsum(weights)
    if not math.isfinite(total) or total<=0: raise ValueError("Positive finite weight sum")
    normalized=tuple(x/total for x in weights)
    cuts=tuple(math.fsum(normalized[:i+1]) for i in range(len(weights)-1))+(1.,)
    if any(not 0<=x<=1 for x in cuts) or any(a>b for a,b in zip(cuts,cuts[1:])):
        raise FloatingPointError("Rounded cumulative probabilities are not monotone")
    return {"weights":weights,"sum_f64":total,"normalized_f64":normalized,"cdf_f64":cuts}

def choose(weights,uniform):
    if type(uniform) is not float or not math.isfinite(uniform) or not 0<=uniform<1:
        raise ValueError("Explicit F64 uniform in [0,1)")
    row=cdf(weights)
    selected=next(i for i,edge in enumerate(row["cdf_f64"]) if uniform<edge)
    return {**row,"uniform":uniform,"selected":selected,
            "rule":"strict u<cdf; boundaries enter the next bucket; last edge is exactly1"}

def midpoint(weights,index):
    row=cdf(weights)
    if type(index) is not int or not 0<=index<len(weights): raise ValueError("Fixed bucket")
    lo=0. if index==0 else row["cdf_f64"][index-1]
    hi=row["cdf_f64"][index]
    value=lo+(hi-lo)/2
    if not lo<=value<hi or choose(weights,value)["selected"]!=index:
        raise ValueError("No valid midpoint for the fixed bucket")
    return {"uniform":value,"index":index,"interval":(lo,hi),"cdf":row}
