"""Paired, same-charge arithmetic. An expected advantage is not a pathwise guarantee."""
from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha256
import json


def context(actions,rewards,fees,allowed,incumbent,candidate,continuation):
    """Bind the comparison to all visible data and no alternative or future observations."""
    n = len(actions)
    if (n!=len(rewards) or n+1!=len(fees) or len(fees)!=len(allowed)
            or type(continuation) is not str or not continuation.strip()):
        raise ValueError("prefix dimensions")
    for price,legal in zip(fees,allowed,strict=True):
        if (len(price)!=4 or len(legal)!=4 or
                not all(type(x) is float and .05<=x<=.6 for x in price) or
                not all(type(x) is bool for x in legal)):
            raise ValueError("invalid schedule")
    def valid(act,row):
        return type(act) is int and 0<=act<=4 and (act==0 or row[act-1])
    for a,r,row in zip(actions,rewards,allowed[:-1],strict=True):
        if not valid(a,row) or type(r) is not int or r not in (0,1) or (a==0 and r):
            raise ValueError("invalid observed action or feedback")
    if (not valid(incumbent,allowed[-1]) or not valid(candidate,allowed[-1])
            or incumbent==candidate):
        raise ValueError("invalid intervention")
    source = (continuation,actions,rewards,fees,allowed,incumbent,candidate)
    return sha256(json.dumps(source,allow_nan=False,separators=(",",":")).encode()).hexdigest()


@dataclass(frozen=True)
class Interval:
    prefix: str
    horizon: int
    low_fee: F
    high_fee: F
    lower_at_low: F
    lower_at_high: F
    max_extra: F

    def __post_init__(self):
        if (type(self.prefix) is not str or len(self.prefix)!=64
                or any(c not in "0123456789abcdef" for c in self.prefix) or
                type(self.horizon) is not int or self.horizon<1):
            raise ValueError("missing context")
        if any(type(q) is not F for q in (self.low_fee,self.high_fee,self.lower_at_low,
                                           self.lower_at_high,self.max_extra)):
            raise ValueError("use rational bounds on the same scale")
        if self.low_fee<0 or self.high_fee<self.low_fee or self.max_extra<0:
            raise ValueError("fee or cost interval")

    @property
    def worst_lower(self):
        return min(self.lower_at_low,self.lower_at_high)-self.max_extra


def allows(bound, prefix, horizon, low, high):
    """Pure numeric filter. Caller must establish that both bounds are valid for this fixed policy."""
    return (type(bound) is Interval and type(prefix) is str and type(horizon) is int and type(low) is type(high) is F
            and (bound.prefix,bound.horizon,bound.low_fee,bound.high_fee)==(prefix,horizon,low,high)
            and bound.worst_lower>0)


def no_information(fee_a, fee_b, active_b, horizon, scale):
    """Valid pathwise lower bound using only current charges and known world support."""
    if (type(fee_a) is not F or type(fee_b) is not F or type(scale) is not F or scale<0
        or type(active_b) is not bool or type(horizon) is not int or horizon<1
        or min(fee_a,fee_b)<0 or max(fee_a,fee_b)>F(3,5)
        or (not active_b and fee_b!=0)):
        raise ValueError("unsupported costs")
    # Immediate reward difference >= -1 if the incumbent acts, otherwise >= 0.
    # Later a proposed path earns at least -0.6*scale, incumbent at most +1.
    return -int(active_b)-scale*(fee_a-fee_b)-(horizon-1)*(1+scale*F(3,5))


def exact_gate(success_diff, charge_diff, denominator, cost_upper=0):
    """Revenue and charge numerators share one positive denominator. Charge interval [1,2]."""
    if (not all(type(x) is int for x in (success_diff,charge_diff,denominator,cost_upper)) or
            denominator<=0 or cost_upper<0):
        raise ValueError("invalid unit")
    lo = success_diff-charge_diff
    hi = success_diff-2*charge_diff
    if min(lo,hi)>cost_upper:
        return True
    return False
