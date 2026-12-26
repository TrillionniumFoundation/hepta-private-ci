"""Envelope each PMF before pooling. Bootstrap approximation never determines point inequalities."""
from collections import Counter
from fractions import Fraction as F
import numpy as np
from ..reproduce import require

DEN = 1<<80


def floor_word(x):
    return (x.numerator*DEN)//x.denominator


def bounds(rows,summary):
    left,right = Counter(),Counter()
    lo = hi = 0
    for r in rows:
        pmf,calls = r["payoff"],r["calls"]
        require(sum(pmf.values())==1 and min(pmf.values())>0,"law")
        truncated = {k:floor_word(p) for k,p in pmf.items()}
        rem = DEN-sum(truncated.values())
        require(0<=rem<len(pmf),"lost mass")
        left.update(truncated)
        right.update(truncated)
        left[min(pmf)] += rem
        right[max(pmf)] += rem
        lo += floor_word(calls)
        hi -= floor_word(-calls)
    def score(total,n):
        return summary.metrics({k:F(v,DEN*len(rows)) for k,v in total.items()},
                               F(n,DEN*len(rows)),F(1))
    lower,upper = score(left,hi),score(right,lo)
    box = {k:(lower[k],upper[k]) for k in ("J","mean")}
    box.update({k:(upper[k],lower[k]) for k in ("calls","pooled_CVaR95")})
    require(all(0<=v-u<=F(1,10**18) for u,v in box.values()),"enclosure width")
    return box


def gates(base,candidate):
    return dict(mean=candidate["mean"][0]>=base["mean"][1],
                calls=candidate["calls"][1]<=base["calls"][0],
                risk=candidate["pooled_CVaR95"][1]<=base["pooled_CVaR95"][0],
                J=candidate["J"][0]>base["J"][1])


def interval(box,summary):
    return {k:[summary.interval(a)[0],summary.interval(b)[1]] for k,(a,b) in box.items()}


def resampled(rows,weights):
    n = len(rows)
    require(weights.ndim==2 and weights.shape[1]==n,"weights")
    # Flatten and sort once. Pair weights apply to entire worlds, including unchanged worlds.
    points = sorted((float(x),j,float(p)) for j,row in enumerate(rows)
                     for x,p in row["payoff"].items())
    val,source,mass = map(np.asarray,zip(*points))
    avg = weights @ np.asarray([float(r["mean"]) for r in rows])
    calls = weights @ np.asarray([float(r["calls"]) for r in rows])
    risk = []
    for start in range(0,len(weights),64):
        packet = weights[start:start+64,source]*mass
        prior = packet.cumsum(axis=1)-packet
        take = np.minimum(np.maximum(0.,.05-prior),packet)
        risk.append(-(take@val)/.05)
    risk = np.concatenate(risk)
    return dict(mean=avg,pooled_CVaR95=risk,calls=calls,J=avg-risk/4-calls/100)
