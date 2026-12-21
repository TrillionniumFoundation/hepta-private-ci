"""Conditional retention identities; no sampler, fitted gate or native runtime."""
from fractions import Fraction as F
import math


def prob(value, name):
    if type(value) is not F or not 0 <= value <= 1:
        raise ValueError(name + " requires Fraction in [0,1]")


def rates(p, q, r):
    for value, name in ((p, "p"), (q, "q"), (r, "r")):
        prob(value, name)
    if q + r > 1:
        raise ValueError("q+r exceeds one")


def moments(cf, cl, empty):
    return dict(correct_first=cf, correct_latest=cl, empty=empty,
                mse_first=2 * (1 - cf) - empty, mse_latest=2 * (1 - cl) - empty)


def stationary(p, q, r, horizon):
    """MSE uses mean zero and variance one; probabilities are exact."""
    rates(p, q, r)
    if type(horizon) is not int or not 0 <= horizon <= 4096:
        raise ValueError("strict bounded HOLD horizon")
    h, s = 1 - q - r, q + r
    empty = h ** horizon * (1 - p)
    if s:
        empty += r / s * (1 - h ** horizon)
    return moments(p * (1 - r) ** horizon, p * h ** horizon, empty)


def nonstationary(p, hazards):
    prob(p, "p")
    if type(hazards) is not tuple or len(hazards) > 4096:
        raise ValueError("bounded tuple of hazard pairs")
    for item in hazards:
        if type(item) is not tuple or len(item) != 2:
            raise ValueError("exact (q,r) tuple")
        rates(p, *item)
    hs = tuple(1 - q - r for q, r in hazards)
    all_h = math.prod(hs, start=F(1))
    empty = (1 - p) * all_h
    for k, (_, r) in enumerate(hazards):
        empty += r * math.prod(hs[k + 1:], start=F(1))
    return moments(p * math.prod((1 - r for _, r in hazards), start=F(1)), p * all_h, empty)


def mixture(regimes, horizon):
    """Exact finite integration and posterior given initial success."""
    if type(regimes) is not tuple or not 1 <= len(regimes) <= 64:
        raise ValueError("bounded nonempty regime tuple")
    for item in regimes:
        if type(item) is not tuple or len(item) != 4:
            raise ValueError("exact (weight,p,q,r) tuple")
        w, p, q, r = item
        prob(w, "weight")
        if w == 0:
            raise ValueError("positive weights")
        rates(p, q, r)
    if sum(x[0] for x in regimes) != 1:
        raise ValueError("weights must sum to one")
    rows = [(w, stationary(p, q, r, horizon)) for w, p, q, r in regimes]
    out = {k: sum(w * row[k] for w, row in rows) for k in rows[0][1]}
    initial = sum(w * p for w, p, _, _ in regimes)
    out["initial_success"] = initial
    out["conditional_correct_first"] = out["correct_first"] / initial if initial else None
    out["conditional_correct_latest"] = out["correct_latest"] / initial if initial else None
    return out


def encode(value):
    if type(value) is F:
        return [str(value.numerator), str(value.denominator)]
    if type(value) is dict:
        return {k: encode(v) for k, v in value.items()}
    if type(value) in (tuple, list):
        return [encode(x) for x in value]
    return value
