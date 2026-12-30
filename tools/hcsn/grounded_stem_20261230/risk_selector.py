"""Strict two-class terminal order control under calibrated symmetric latent hazards.

This module never infers a target from the evaluation label. The caller supplies
the preferred channel and a fixed threshold before any event. Time is measured
in a common model clock, both h=r=1/2 and both drift offsets identical.
"""
import json
import math

import numpy as np


K = .75
H = .5
AMP = H/4
LIMIT = 2*math.log(1.5)


def choose(a1, a2, b1, b2, remaining, preferred, threshold=0.):
    """Return intensities valid at the current instant. Re-evaluate at crossings.

    Channel indices are 1,2. Positive margin is required, equality fails.
    """
    if (type(a1) is not int or a1 not in (0,1) or type(a2) is not int or a2 not in (0,1)
            or type(preferred) is not int or preferred not in (1,2)
            or not 0<=b1<=1 or not 0<=b2<=1 or not 0<=remaining<=LIMIT
            or not math.isfinite(threshold)):
        raise ValueError("symmetric short-horizon selector domain")
    sign = 1 if preferred==1 else -1
    zero_future_margin = sign*(b1-b2)*math.exp(-K*remaining)-threshold
    reach = -AMP*math.expm1(-K*remaining)
    positive = zero_future_margin>0.
    shared = H if positive==(a1==a2) else 0.
    return dict(regime="same" if positive else "opposite", gamma=shared,
                only_first=H-shared, only_second=H-shared, preferred=preferred,
                reach_low=zero_future_margin-reach, reach_high=zero_future_margin+reach)


def success_bounds(panels=1024):
    """Counterexample of risk_order. Count first hits in positive runs 1 and 2.

    Paths requiring further positive runs need at least four flips before T.
    Monotonicity in each integration variable gives real-arithmetic endpoint bounds.
    Floating-point endpoints are checks, not interval arithmetic.
    """
    if type(panels) is not int or not 2<=panels<=4096:
        raise ValueError("panels")
    horizon, cut = .5,.30
    ez = math.exp(K*cut)
    c = (math.exp(K*horizon)-ez)/2
    no_negative_until_cut = math.exp(-H*cut)
    # u = first transition to the negative state, w = duration of negative run.
    # While u <= cut, the crossing time t*(u,w) is nondecreasing in both.
    offsets = np.arange(panels+1,dtype=float)/panels
    low,high = 0.,0.
    for i in range(panels+1):
        u = i*cut/panels
        width = math.log1p(c*math.exp(-K*u))/K
        w = width*offsets
        t = np.log(ez+2*math.exp(K*u)*np.expm1(K*w))/K
        if (np.any(np.diff(t)<0.) or abs(t[-1]-horizon)>1e-13 or
                np.any(t<u+w-1e-13)):
            raise ArithmeticError("first passage domain")
        density = H**2*np.exp(-H*t)
        if i>0:
            low+=float(density[1:].sum())*width/panels
        if i<panels:
            high+=float(density[:-1].sum())*width/panels
    low *= cut/panels
    high *= cut/panels
    lam = H*horizon
    tail = 1-math.exp(-lam)*(1+lam+lam**2/2+lam**3/6)
    lo = no_negative_until_cut+low
    hi = no_negative_until_cut+high+tail
    if not 0<lo<hi<1:
        raise ValueError("bounds")
    return dict(panels=panels, first_positive_run=no_negative_until_cut,
                second_positive_run=[low,high], after_two_runs_upper=tail,
                success=[lo,hi], error=[1-hi,1-lo])


def main():
    from importlib import import_module
    study=import_module(".risk_order",__package__) if __package__ else import_module("risk_order")
    fixed=study.ranking()
    policy=success_bounds()
    if not policy["success"][0]>fixed["opposite_success_interval"][1]:
        raise ArithmeticError("comparison")
    print(json.dumps(dict(certificate_clock_limit=LIMIT,horizon=.5,preferred=1,
                          first_call=choose(1,0,.5,.5+fixed["initial_B2_minus_B1"],.5,1),
                          same_success=fixed["same_success"],
                          opposite_success=fixed["opposite_success_interval"],adaptive=policy),
                     indent=2,allow_nan=False))


if __name__=="__main__":
    main()
