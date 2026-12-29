"""Exact checks of the materialized head for a narrowly defined line-search contract.

All inputs are machine values after the caller's validation and conversion.
Keep one power-of-two denominator per input array. Results compare integers.
"""
from fractions import Fraction

import numpy as np


def scaled(values):
    a = np.asarray(values)
    pairs = [float(v).as_integer_ratio() for v in a.flat]
    den = max((d for _,d in pairs),default=1)
    ints = np.array([n*(den//d) for n,d in pairs],dtype=object)
    return ints.reshape(a.shape),den


def squared(a):
    return sum(int(x)**2 for x in a.flat)


def confirm(old,candidate,keys,desired,protect,*,penalty,budget,tolerance):
    """Return exact predicates for F32 old/new and F64 inputs, after rounding."""
    w,q = scaled(np.stack([old,candidate]))
    diff = w[1]-w[0]
    energy = Fraction(squared(diff),q*q)
    bound_ok = energy <= Fraction(budget)**2
    p,r = scaled(protect)
    shift = max((abs(int(v)) for v in (p@diff.T).flat),default=0)
    protected = Fraction(shift,r*q) <= Fraction(tolerance)
    x,s = scaled(keys)
    y,t = scaled(desired)
    den = max(t,s*q)
    goal = y*(den//t)
    before,after = (squared(goal-(x@v.T)*(den//(q*s))) for v in w)
    descent = Fraction(before-after,den**2) > Fraction(penalty)*energy
    return dict(budget=bound_ok,protection=protected,improvement=descent)
