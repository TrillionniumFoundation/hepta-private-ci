"""Exact local resource allocation for a declared concave quadratic Hamiltonian.

This solves a pointwise surrogate, not a neural model's global control problem.
Scores, positive congestion coefficients, and capacity are supplied by the caller.
Binary floating scores require an explicit Fraction.from_float conversion.
"""

from dataclasses import dataclass
from fractions import Fraction as F


def rational(value):
    if isinstance(value, bool) or not isinstance(value, (int, F)):
        raise TypeError("Use explicit integers or Fractions for the declared problem")
    return F(value)


@dataclass(frozen=True)
class Allocation:
    rates: tuple
    capacity_price: F
    objective: F


def allocate(scores, congestion, capacity):
    """Maximize sum(h_m*a_m - eta_m*a_m**2/2), a>=0, sum(a)<=capacity."""
    h = tuple(map(rational, scores))
    eta = tuple(map(rational, congestion))
    total = rational(capacity)
    if not h or len(h) != len(eta) or total < 0 or any(v <= 0 for v in eta):
        raise ValueError("Nonempty matched vectors, positive congestion, nonnegative capacity required")
    if total == 0:
        return Allocation(tuple(F(0) for _ in h), max(F(0), *h), F(0))

    free = tuple(max(F(0), value) / cost for value, cost in zip(h, eta, strict=True))
    price = F(0)
    rates = free
    if sum(free) > total:
        order = sorted(range(len(h)), key=lambda index: h[index], reverse=True)
        weighted_scores, inverse_costs = F(0), F(0)
        for count, index in enumerate(order, start=1):
            weighted_scores += h[index] / eta[index]
            inverse_costs += 1 / eta[index]
            candidate = (weighted_scores - total) / inverse_costs
            next_score = h[order[count]] if count < len(order) else None
            if candidate >= 0 and candidate <= h[index] and (next_score is None or candidate >= next_score):
                price = candidate
                rates = tuple(max(F(0), value - price) / cost for value, cost in zip(h, eta, strict=True))
                break
        else:
            raise ArithmeticError("No active set satisfies the declared convex problem")
    value = sum(score * rate - cost * rate * rate / 2
                for score, cost, rate in zip(h, eta, rates, strict=True))
    return Allocation(rates, price, value)
