"""Verified scalar enclosures from the prior exact finite-PMF reference."""
from fractions import Fraction as F
import prior_core

SCALE = 1 << 32


def quantize(value, scale=SCALE):
    x = value*scale
    low, high = x.numerator//x.denominator, -((-x.numerator)//x.denominator)
    assert F(low,scale) <= value <= F(high,scale)
    return [low,high]


def model(parent, safe, global_policy, scale=SCALE):
    exact = prior_core.law_model(parent,safe,global_policy)
    out = {key:{metric:quantize(exact[key][metric],scale)
                for metric in ('mean','CVaR','calls')}
           for key in ('parent','safe','global')}
    out['risk_lines'] = [{'safe':quantize(a,scale),'global':quantize(a+b,scale)}
                         for eta,a,b in exact['lines']]
    return out, exact


def exact_mixture(left,right,t):
    out = {}
    for scale,(pmf,calls) in ((1-t,left),(t,right)):
        for reward,mass in pmf.items():
            if scale:
                out[reward] = out.get(reward,F(0))+scale*mass
    return out,(1-t)*left[1]+t*right[1]


def tail_fill(pmf,calls):
    remaining, total = F(1,20), F(0)
    for reward,mass in sorted(pmf.items()):
        take = min(remaining,mass); total -= reward*take; remaining -= take
        if remaining == 0:break
    assert remaining == 0
    mean = sum((reward*mass for reward,mass in pmf.items()),F(0))
    risk = total*20
    return {'mean':mean,'CVaR':risk,'calls':calls,'J':mean-risk/4-calls/100}
