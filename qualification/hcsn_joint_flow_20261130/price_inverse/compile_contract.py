"""Compile physical probes into a new price contract. Numerical probes are the only observations."""
from dataclasses import replace
import math
from numbers import Integral

from kernel import rates
from two_cdf import invert_deadlines


def calibrate_contract(template, prices_cls, *, start, early_time, late_time, counts,
                       quote_margins, measured_puts):
    """Match a three-bin first-hit panel and two genuine absolute common-wall put quotes.

    The template specifies the unobserved nuisance family (maturity, premium, tax,
    recovery and coupon/principal ratio). The two clocks are in physical time units.
    Returns a new contract, with neither reset nor network weights inferred.
    """
    if len(counts)!=3 or any(not isinstance(n,Integral) or n<0 for n in counts) or sum(counts)==0:
        raise ValueError("Require nonnegative integer counts (early, middle, right-censored)")
    if not all(math.isfinite(z) for z in (start,early_time,late_time,*quote_margins,*measured_puts)):
        raise ValueError("Clocks, margins and prices must be finite")
    if not (start>0 and 0<early_time<late_time and len(quote_margins)==len(measured_puts)==2):
        raise ValueError("Require a calibrated positive start, two deadlines and two put quotes")
    x1,x2=quote_margins
    q1,q2=measured_puts
    if not (0<x1<x2 and 0<q2<q1):
        raise ValueError("Continuation-side put quotes must be positive and strictly decreasing")
    p1=counts[0]/sum(counts)
    p2=(counts[0]+counts[1])/sum(counts)
    fit=invert_deadlines(start,1.,late_time/early_time,p1,p2)
    if fit["status"]!="valid":
        raise ValueError("First-passage probability inverse failed: "+fit["status"])
    a,v=fit["a"],fit["v"]
    gamma=(math.log(q1)-math.log(q2))/(x2-x1)
    rt,dt=rates(a,v,gamma)
    if min(rt,dt)<=0:
        raise ValueError("Joint first-passage and quote probes give nonpositive discount or payout")
    provisional=replace(template,r=rt/early_time,payout=dt/early_time,sigma=math.sqrt(v/early_time))
    base=prices_cls(provisional).boundary
    try:
        observed_wall=math.exp(math.log(gamma)+math.log(q1)+gamma*x1)
    except OverflowError as exc:
        raise ValueError("Absolute quotes imply an unrepresentable equilibrium wall") from exc
    if not (math.isfinite(base) and base>0 and math.isfinite(observed_wall) and observed_wall>0):
        raise ValueError("Nuisance family or observed quotes have an unusable equilibrium wall")
    b=observed_wall/base
    return replace(provisional,principal=b*provisional.principal,coupon=b*provisional.coupon)
