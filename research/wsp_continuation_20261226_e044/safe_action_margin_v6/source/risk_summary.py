"""Exact pooled metrics with small outward display intervals, never a population CI."""
from fractions import Fraction as F
import hashlib
import math


def interval(value):
    middle = float(value)
    assert math.isfinite(middle)
    lower = math.nextafter(middle,-math.inf) if F(middle) > value else middle
    upper = math.nextafter(middle,math.inf) if F(middle) < value else middle
    assert F(lower) <= value <= F(upper)
    return lower,upper


def scalar(value):
    lower,upper = interval(value)
    numerator = abs(value.numerator).to_bytes((abs(value.numerator).bit_length()+7)//8,'big')
    denominator = value.denominator.to_bytes((value.denominator.bit_length()+7)//8,'big')
    encoding = (bytes([value < 0])+len(numerator).to_bytes(8,'big')+numerator
                +len(denominator).to_bytes(8,'big')+denominator)
    result = dict(lower=lower,upper=upper,display=float(value),
                  exact_rational_identity_sha256=hashlib.sha256(encoding).hexdigest())
    if max(abs(value.numerator).bit_length(),value.denominator.bit_length()) <= 4096:
        result['exact'] = str(value)
    return result


def metrics(payoff,calls,eta):
    assert sum(payoff.values(),F(0)) == 1 and 1 <= calls <= 7
    mean = sum((r*p for r,p in payoff.items()),F(0))
    hinge = sum((p*max(-r-eta,F(0)) for r,p in payoff.items()),F(0))
    remain,tail = F(1,20),F(0)
    for reward,mass in sorted(payoff.items()):
        take = min(remain,mass)
        tail -= take*reward
        remain -= take
        if not remain:
            break
    assert remain == 0
    risk = 20*tail
    support = mean-5*hinge-calls/100-eta/4
    objective = mean-risk/4-calls/100
    assert objective >= support
    return dict(mean=mean,pooled_CVaR95=risk,calls=calls,J=objective,F_eta=support,
                eta_gap=objective-support)


def display(values):
    return {name:scalar(value) for name,value in values.items()}

