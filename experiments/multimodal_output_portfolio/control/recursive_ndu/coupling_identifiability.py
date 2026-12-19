#!/usr/bin/env python3
"""Finite coupling ambiguity for a four-output NDU proxy; no neural efficacy claim."""
from decimal import Decimal, localcontext
from fractions import Fraction
import itertools
import math

F = Fraction
STATES = tuple(itertools.product((0, 1), repeat=4))
LOW, HIGH = F(1, 10), F(9, 10)


def law(epsilon):
    epsilon = F(epsilon)
    if not -1 <= epsilon <= 1:
        raise ValueError("epsilon must lie in [-1,1]")
    return tuple((1 + epsilon * (-1) ** sum(s)) / 16 for s in STATES)


def qualities(state):
    return tuple(LOW + (HIGH - LOW) * bit for bit in state)


def utility(q):
    q = tuple(F(v) for v in q)
    if len(q) != 4 or any(not 0 <= v <= 1 for v in q):
        raise ValueError("four qualities in [0,1] required")
    return F(11, 20) * sum(q) / 4 + F(9, 20) * math.prod(q)


PAYOFFS = tuple(utility(qualities(s)) for s in STATES)


def expectation(probabilities, values):
    if len(probabilities) != len(values) or sum(probabilities) != 1:
        raise ValueError("probability geometry")
    if any(p < 0 for p in probabilities):
        raise ValueError("negative probability")
    return sum((p * v for p, v in zip(probabilities, values)), F(0))


def marginal(probabilities, subset):
    subset = tuple(subset)
    if not subset or len(set(subset)) != len(subset) or any(j not in range(4) for j in subset):
        raise ValueError("nonempty distinct coordinate subset")
    answer = {bits: F(0) for bits in itertools.product((0, 1), repeat=len(subset))}
    for s, p in zip(STATES, probabilities):
        answer[tuple(s[j] for j in subset)] += p
    return answer


def decimal_value(value):
    value = F(value)
    return Decimal(value.numerator) / Decimal(value.denominator)


def certainty_equivalent(probabilities, values, eta, precision=90):
    eta = F(eta)
    if eta < 0:
        raise ValueError("nonnegative eta required")
    expectation(probabilities, values)
    with localcontext() as ctx:
        ctx.prec = precision
        if eta == 0:
            return +decimal_value(expectation(probabilities, values))
        rate = decimal_value(eta)
        moment = sum((decimal_value(p) * (-rate * decimal_value(u)).exp()
                      for p, u in zip(probabilities, values)), Decimal(0))
        return +(-moment.ln() / rate)


def exp_minus_bounds(x, terms=80):
    """Exact rational enclosure using a positive Taylor series and geometric tail."""
    x = F(x)
    if x < 0 or terms < 1 or x >= terms + 2:
        raise ValueError("require 0 <= x < terms+2")
    if x == 0:
        return F(1), F(1)
    term = total = F(1)
    for k in range(1, terms + 1):
        term = term * x / k
        total += term
    next_term = term * x / (terms + 1)
    upper_exp = total + next_term / (1 - x / (terms + 2))
    return 1 / upper_exp, 1 / total


def moment_bounds(probabilities, values, eta, terms=80):
    expectation(probabilities, values)
    eta = F(eta)
    if eta < 0 or any(u < 0 for u in values):
        raise ValueError("nonnegative eta/payoffs required")
    pairs = [exp_minus_bounds(eta * u, terms) for u in values]
    return tuple(sum((p * interval[j] for p, interval in zip(probabilities, pairs)), F(0))
                 for j in (0, 1))


def worst_endpoint(eta, precision=90):
    """Static ambiguity only: a single unknown epsilon determines the joint law."""
    values = [(e, certainty_equivalent(law(e), PAYOFFS, eta, precision)) for e in (-1, 1)]
    return min(values, key=lambda pair: (pair[1], pair[0]))
