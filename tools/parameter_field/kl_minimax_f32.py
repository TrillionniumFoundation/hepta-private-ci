"""Exact-interval minimax selection on the positive finite F32 storage grid.

The objective is the maximum endpoint KL of a one-dimensional uncertainty
interval. It is a full-path KL component, not measured predictive loss. No
teacher coefficient, task label, or random observation enters this interface.
"""
from fractions import Fraction
import struct

from .endpoint_counts import Interval, log_interval

MAX_FINITE_BITS = 0x7F7FFFFF


def stored_value(bits):
    if not isinstance(bits, int) or not 1 <= bits <= MAX_FINITE_BITS:
        raise ValueError("positive finite F32 bit pattern required")
    return Fraction.from_float(struct.unpack("<f", struct.pack("<I", bits))[0])


def _first_at_least(value, strict=False):
    left, right = 1, MAX_FINITE_BITS+1
    while left < right:
        middle = (left+right)//2
        actual = stored_value(middle)
        reaches = actual > value if strict else actual >= value
        if reaches:
            right = middle
        else:
            left = middle+1
    return left


def divergence(actual, candidate, *, kind, terms=24):
    """Outward rational enclosure of Poisson-rate or Bernoulli KL."""
    if not isinstance(actual, Fraction) or not isinstance(candidate, Fraction):
        raise ValueError("exact rational coefficients required")
    if kind == "rate":
        if min(actual, candidate) <= 0:
            raise ValueError("strictly positive rates required")
        first = log_interval(actual/candidate, terms=terms)
        lower = actual*first.lower+candidate-actual
        upper = actual*first.upper+candidate-actual
    elif kind == "emission":
        if not 0 < actual < 1 or not 0 < candidate < 1:
            raise ValueError("strictly interior emission probabilities required")
        first = log_interval(actual/candidate, terms=terms)
        second = log_interval((1-actual)/(1-candidate), terms=terms)
        lower = actual*first.lower+(1-actual)*second.lower
        upper = actual*first.upper+(1-actual)*second.upper
    else:
        raise ValueError("kind must be rate or emission")
    return Interval(max(Fraction(0), lower), max(Fraction(0), upper))


def objective(interval, candidate, *, kind, terms=24):
    values = [divergence(p, candidate, kind=kind, terms=terms)
              for p in (interval.lower, interval.upper)]
    return Interval(max(x.lower for x in values), max(x.upper for x in values))


def minimax_f32(interval, *, kind):
    """Return a verified grid optimum, or explicitly decline an unresolved tie.

Endpoint KL difference increases strictly with the stored candidate. Before
its unique zero the upper endpoint dominates and the objective decreases;
after the zero the lower endpoint dominates and the objective increases.
Only the two adjacent feasible storage values can therefore be optimal.
"""
    if not isinstance(interval, Interval) or kind not in ("rate", "emission"):
        raise ValueError("exact interval and declared divergence kind required")
    if interval.lower <= 0 or kind == "emission" and interval.upper >= 1:
        raise ValueError("strictly interior coefficient interval required")
    first = _first_at_least(interval.lower)
    last = _first_at_least(interval.upper, strict=True)-1
    if first > last or first > MAX_FINITE_BITS:
        return {"status": "no_f32_in_interval", "candidate": None}
    evaluations = 0

    def sign(bits):
        nonlocal evaluations
        q = stored_value(bits)
        if kind == "emission" and interval.lower+interval.upper == 1 and q == Fraction(1, 2):
            return 0
        for terms in (24, 48, 64):
            evaluations += 1
            low = divergence(interval.lower, q, kind=kind, terms=terms)
            high = divergence(interval.upper, q, kind=kind, terms=terms)
            lower, upper = low.lower-high.upper, low.upper-high.lower
            if lower > 0:
                return 1
            if upper < 0:
                return -1
            if lower == upper == 0:
                return 0
        return None

    candidates = None
    if first == last:
        candidates = [first]
    else:
        left_sign, right_sign = sign(first), sign(last)
        if left_sign is None or right_sign is None:
            return {"status": "unresolved_endpoint_sign", "candidate": None}
        if left_sign >= 0:
            candidates = [first]
        elif right_sign <= 0:
            candidates = [last]
        else:
            left, right = first, last
            while right-left > 1:
                middle = (left+right)//2
                current = sign(middle)
                if current is None:
                    return {"status": "unresolved_interior_sign", "candidate": None}
                if current == 0:
                    candidates = [middle]
                    break
                if current < 0:
                    left = middle
                else:
                    right = middle
            if candidates is None:
                candidates = [left, right]

    selected, optimal_values = None, None
    for terms in (24, 48, 64):
        bounds = [objective(interval, stored_value(b), kind=kind, terms=terms)
                  for b in candidates]
        if len(candidates) == 1:
            selected, optimal_values = 0, candidates
        elif bounds[0].upper < bounds[1].lower:
            selected, optimal_values = 0, [candidates[0]]
        elif bounds[1].upper < bounds[0].lower:
            selected, optimal_values = 1, [candidates[1]]
        elif (kind == "emission" and interval.lower+interval.upper == 1
              and sum(stored_value(b) for b in candidates) == 1):
            selected, optimal_values = 0, candidates
        if selected is not None:
            break
    if selected is None:
        return {"status": "unresolved_objective_comparison", "candidate": None,
                "adjacent_bits": candidates}
    bits = candidates[selected]
    return {"status": "verified_minimax_f32", "candidate": stored_value(bits),
            "bits": bits, "objective": bounds[selected], "optimal_bits": optimal_values,
            "adjacent_bits": candidates, "feasible_storage_values": last-first+1,
            "interval_sign_evaluations": evaluations, "final_log_series_terms": terms,
            "scope": "Minimizer of the endpoint KL maximum on the feasible F32 grid; no predictive-risk optimality claim"}
