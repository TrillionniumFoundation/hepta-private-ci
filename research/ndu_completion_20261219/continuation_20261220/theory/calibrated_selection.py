"""Finite-policy task-risk/NDU selection using exact rational arithmetic.

The caller must freeze full observation-adapted policies before obtaining an
independent calibration cohort. Rows are independent deployment units, not
correlated paths/tokens. Moment intervals must enclose exp(-rho * net_reward).
The code validates data shape and arithmetic; it cannot establish independence,
truth of semantic labels, interval provenance, or absence of target leakage.
"""

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations
from math import isqrt


@dataclass(frozen=True)
class Observation:
    unit: str
    failure: F
    moment_lower: F
    moment_upper: F


@dataclass(frozen=True)
class Bounds:
    policy: str
    risk_upper: F
    moment_lower: F
    moment_upper: F


@dataclass(frozen=True)
class Calibration:
    bounds: tuple[Bounds, ...]
    radius: F
    independent_units: int
    tails: int
    log2_ceiling: int


@dataclass(frozen=True)
class Selection:
    weights: tuple[tuple[str, F], ...]
    risk_upper: F
    moment_lower: F
    moment_upper: F


def rational_radius(n: int, tails: int, alpha: F, bits: int = 20) -> tuple[F, int]:
    """Conservative Hoeffding radius, with no floating-point/transcendentals.

For k = ceil(log2(tails/alpha)), e**(-k) < 2**(-k) <= alpha/tails.
Return an upward dyadic rounding of sqrt(k / (2*n)).
"""
    if n < 1 or tails < 1 or not F(0) < alpha < F(1) or not 1 <= bits <= 128:
        raise ValueError("positive sample/tail counts, alpha in (0,1), bits in [1,128] required")
    k, power = 0, 1
    while F(power) < F(tails) / alpha:
        k, power = k + 1, power * 2
    scale = 1 << bits
    numerator, denominator = k * scale * scale, 2 * n
    root = isqrt(numerator // denominator)
    if root * root * denominator < numerator:
        root += 1
    return F(root, scale), k


def calibrate(
    policies: dict[str, tuple[Observation, ...]],
    moment_range: tuple[F, F],
    alpha: F,
    semantic_miss_bound: F = F(0),
    bits: int = 20,
) -> Calibration:
    """Simultaneous one-sided risk and two-sided moment bounds.

Failure can be a within-unit average in [0,1]. Each policy must use the same
nonempty independent-unit IDs. The miss bound is a supplied uniform upper
bound for P(true failure AND evaluator says success), not an estimated score.
"""
    lo, hi = moment_range
    if not policies or not F(0) < lo < hi or not F(0) <= semantic_miss_bound <= F(1):
        raise ValueError("nonempty policies, positive nontrivial moment range and valid miss bound required")
    unit_set = None
    for name, rows in policies.items():
        units = [row.unit for row in rows]
        if not name or not rows or any(not unit for unit in units) or len(set(units)) != len(units):
            raise ValueError("nonempty policy/unit identifiers and distinct units required")
        if unit_set is None:
            unit_set = set(units)
        elif set(units) != unit_set:
            raise ValueError("policies must use the same calibration units")
        for row in rows:
            if not all(isinstance(x, F) for x in (row.failure, row.moment_lower, row.moment_upper)):
                raise ValueError("observation values must be exact Fraction objects")
            if not F(0) <= row.failure <= F(1) or not lo <= row.moment_lower <= row.moment_upper <= hi:
                raise ValueError("observation outside its predeclared range")
    n, tails = len(unit_set), 3 * len(policies)
    radius, k = rational_radius(n, tails, alpha, bits)
    width = (hi - lo) * radius
    result = []
    for name, rows in sorted(policies.items()):
        avg_failure = sum((row.failure for row in rows), F(0)) / n
        avg_lo = sum((row.moment_lower for row in rows), F(0)) / n
        avg_hi = sum((row.moment_upper for row in rows), F(0)) / n
        result.append(Bounds(
            name,
            min(F(1), avg_failure + radius + semantic_miss_bound),
            max(lo, avg_lo - width),
            min(hi, avg_hi + width),
        ))
    return Calibration(tuple(result), radius, n, tails, k)


def _mixture(rows: tuple[Bounds, ...], weights: tuple[F, ...]) -> Selection:
    return Selection(
        tuple(sorted((row.policy, weight) for row, weight in zip(rows, weights) if weight)),
        sum((weight * row.risk_upper for row, weight in zip(rows, weights)), F(0)),
        sum((weight * row.moment_lower for row, weight in zip(rows, weights)), F(0)),
        sum((weight * row.moment_upper for row, weight in zip(rows, weights)), F(0)),
    )


def select(bounds: tuple[Bounds, ...], risk_limit: F) -> Selection | None:
    """Minimize the moment upper bound under the risk upper-bound constraint.

Mixtures choose a full policy with a coin independent of the future input and
hold that policy for the whole trajectory. State-dependent switching is a
different policy and needs its own calibration row.
"""
    if not F(0) <= risk_limit <= F(1) or len({row.policy for row in bounds}) != len(bounds):
        raise ValueError("valid risk limit and distinct policy names required")
    for row in bounds:
        if not F(0) <= row.risk_upper <= F(1) or not F(0) < row.moment_lower <= row.moment_upper:
            raise ValueError("invalid policy bounds")
    candidates = [_mixture((row,), (F(1),)) for row in bounds if row.risk_upper <= risk_limit]
    for first, second in combinations(bounds, 2):
        low, high = sorted((first, second), key=lambda row: (row.risk_upper, row.policy))
        if low.risk_upper < risk_limit < high.risk_upper:
            high_weight = (risk_limit - low.risk_upper) / (high.risk_upper - low.risk_upper)
            candidates.append(_mixture((low, high), (1 - high_weight, high_weight)))
    return min(candidates, key=lambda item: (item.moment_upper, len(item.weights), item.weights), default=None)


def round_risk_down(selection: Selection, bounds: tuple[Bounds, ...], denominator: int) -> Selection:
    """Round a selected two-policy mixture toward its lower risk upper bound."""
    if denominator < 1 or not 1 <= len(selection.weights) <= 2:
        raise ValueError("positive denominator and one/two-policy selection required")
    by_name = {row.policy: row for row in bounds}
    pairs = [(by_name[name], weight) for name, weight in selection.weights]
    if len(pairs) == 1:
        return _mixture((pairs[0][0],), (F(1),))
    (low, _), (high, high_weight) = sorted(pairs, key=lambda pair: (pair[0].risk_upper, pair[0].policy))
    rounded = F((denominator * high_weight.numerator) // high_weight.denominator, denominator)
    return _mixture((low, high), (1 - rounded, rounded))


def zero_failure_minimum_units(risk_limit: F, per_policy_tail: F) -> int:
    """Exact smallest n for (1-risk_limit)**n <= per_policy_tail.

This is the zero-failure, Bernoulli-unit inversion for the given tail budget;
it is not a lower bound for every possible inference method or clustered mean.
"""
    if not F(0) < risk_limit < F(1) or not F(0) < per_policy_tail < F(1):
        raise ValueError("risk limit and tail probability must lie in (0,1)")
    n, probability = 0, F(1)
    while probability > per_policy_tail:
        n, probability = n + 1, probability * (1 - risk_limit)
    return n
