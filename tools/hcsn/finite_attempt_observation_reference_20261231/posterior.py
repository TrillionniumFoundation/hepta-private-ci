"""Finite success/attempt budgets under an explicit known observation law.

Pure Fraction research reference. This is not a compiler, observation decoder,
owner, receipt, or permission to spend a physical attempt.
"""
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache

MAX_H = 3
MAX_A = 4


@dataclass(frozen=True)
class Law:
    p: Fraction
    eta: Fraction
    cost: Fraction

    def __post_init__(self):
        if any(type(x) is not Fraction for x in (self.p, self.eta, self.cost)):
            raise TypeError("exact Fraction law required")
        if not Fraction(1, 2) < self.p <= 1 or not 0 <= self.eta <= 1 or self.cost < 0:
            raise ValueError("require 1/2 < p <= 1, 0 <= eta <= 1, cost >= 0")
        if any(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > 64
               for x in (self.p, self.eta, self.cost)):
            raise ValueError("reference input exceeds 64-bit rational profile")


@dataclass(frozen=True)
class Evaluation:
    value: Fraction
    action: str
    q_observe: Fraction | None
    expanded_states: int


def solve(prior, h, a, law):
    """Optimize only at a boundary where all earlier attempts are resolved.

    eta is fixed, known and independent of the hidden label and earlier history.
    A resolved failure supplies no label information but consumes one attempt
    and pays cost. An unresolved physical attempt is not an input to this model.
    """
    if type(law) is not Law or type(prior) is not Fraction:
        raise TypeError("exact Law and Fraction prior required")
    if not 0 <= prior <= 1 or max(abs(prior.numerator).bit_length(),
                                 prior.denominator.bit_length()) > 64:
        raise ValueError("prior outside bounded exact profile")
    if type(h) is not int or type(a) is not int or not 0 <= h <= MAX_H or not 0 <= a <= MAX_A:
        raise ValueError("reference bounds are H <= 3 and A <= 4")

    @lru_cache(maxsize=None)
    def visit(b, successes, attempts):
        stop_zero, stop_one = 1 - b, b
        best = max(stop_zero, stop_one)
        action = "stop_zero" if stop_zero >= stop_one else "stop_one"
        if successes == 0 or attempts == 0:
            return best, action, None
        r = b * law.p + (1 - b) * (1 - law.p)
        observed = Fraction(0)
        if r:
            observed += r * visit(b * law.p / r, successes - 1, attempts - 1)[0]
        if r != 1:
            observed += (1 - r) * visit(
                b * (1 - law.p) / (1 - r), successes - 1, attempts - 1
            )[0]
        q = (-law.cost + law.eta * observed
             + (1 - law.eta) * visit(b, successes, attempts - 1)[0])
        if q > best:
            best, action = q, "observe"
        return best, action, q

    value, action, q_observe = visit(prior, h, a)
    return Evaluation(value, action, q_observe, visit.cache_info().misses)
