"""Exact Belief/action intervals. Rowwise feasibility is not weight realizability."""
from dataclasses import dataclass
from fractions import Fraction as F
import math


@dataclass(frozen=True)
class Interval:
    lower: F
    upper: F
    lower_open: bool = False
    upper_open: bool = False

    @property
    def empty(self):
        return self.lower > self.upper or (self.lower == self.upper and
                                          (self.lower_open or self.upper_open))

    def intersect(self, other):
        low, high = max(self.lower, other.lower), min(self.upper, other.upper)
        return Interval(low, high,
                        (low == self.lower and self.lower_open) or
                        (low == other.lower and other.lower_open),
                        (high == self.upper and self.upper_open) or
                        (high == other.upper and other.upper_open))

    def project(self, requested):
        if self.empty:
            return None
        low, high = float(self.lower), float(self.upper)
        if F(low) < self.lower or (F(low) == self.lower and self.lower_open):
            low = math.nextafter(low, math.inf)
        if F(high) > self.upper or (F(high) == self.upper and self.upper_open):
            high = math.nextafter(high, -math.inf)
        return None if low > high else min(max(float(requested), low), high)


UNIT = Interval(F(0), F(1))


def robust_brier_interval(parent, q_lower, q_upper):
    p, lo, hi = map(F, (parent, q_lower, q_upper))
    if not 0 <= p <= 1 or not 0 <= lo <= hi <= 1:
        raise ValueError("invalid probability or uncertainty interval")
    if p < lo:
        return Interval(p, min(F(1), 2 * lo - p))
    if p > hi:
        return Interval(max(F(0), 2 * hi - p), p)
    return Interval(p, p)


def action_interval(fixed_q, legal, target):
    """Set giving target first legal argmax of Q0..3,1-2p,2p-1."""
    if len(fixed_q) != 4 or len(legal) != 6 or not 0 <= target < 6 or not legal[target]:
        raise ValueError("invalid six-action schema")
    constants = [F(x) for x in fixed_q] + [F(1), F(-1)]
    slopes = [F(0)] * 4 + [F(-2), F(2)]
    result = UNIT
    for other, permitted in enumerate(legal):
        if not permitted or other == target:
            continue
        slope = slopes[target] - slopes[other]
        rhs = constants[other] - constants[target]
        strict = other < target
        if slope == 0:
            if rhs > 0 or (strict and rhs == 0):
                return Interval(F(1), F(0))
        elif slope > 0:
            result = result.intersect(Interval(rhs / slope, F(1), strict, False))
        else:
            result = result.intersect(Interval(F(0), rhs / slope, False, strict))
    return result


def first_legal(scores, legal):
    if len(scores) != 6 or len(legal) != 6 or not any(legal):
        raise ValueError("invalid score axis")
    if not all(math.isfinite(float(x)) for x in scores):
        raise ValueError("nonfinite score")
    return max((i for i in range(6) if legal[i]), key=lambda i: scores[i])


def decoded_q(fixed_q, p):
    return list(fixed_q) + [1 - 2 * p, 2 * p - 1]


def guard(parent, requested, fixed_q, legal, q_lower, q_upper, mode="joint"):
    """Explicit controller; fixed Q0..3, masks and physical state are required.

    Parent continuation/STOP is kept; parent submission may choose either sign.
    Joint mode also enforces nonworse Brier for every supplied q. Evaluation-law
    truth is not an argument. The caller owns validity of the q interval.
    """
    if mode not in ("joint", "joint_no_sign", "brier_only", "stopping_only"):
        raise ValueError("unknown guard mode")
    if not all(math.isfinite(float(p)) and 0 <= p <= 1 for p in (parent, requested)):
        raise ValueError("finite probabilities required")
    parent_action = first_legal(decoded_q(fixed_q, parent), legal)
    targets = [parent_action] if parent_action < 4 else [a for a in (4, 5) if legal[a]]
    if mode == "joint" and parent_action >= 4:
        targets = [a for a in targets if a == parent_action or
                   (a == 5 and F(q_lower) >= F(1, 2)) or
                   (a == 4 and F(q_upper) <= F(1, 2))]
    score = UNIT if mode == "stopping_only" else robust_brier_interval(parent, q_lower, q_upper)
    proposals = []
    for target in (targets if mode != "brier_only" else [None]):
        action = UNIT if target is None else action_interval(fixed_q, legal, target)
        feasible = action.intersect(score)
        p = feasible.project(requested)
        if p is None:
            continue
        observed = first_legal(decoded_q(fixed_q, p), legal)
        if target is not None and observed != target:
            continue
        proposals.append((abs(F(p) - F(requested)), p, observed, target, action, feasible))
    if not proposals:
        return dict(probability=parent, action=parent_action, fallback=True, target=parent_action,
                    action_interval=action_interval(fixed_q, legal, parent_action), brier=score)
    _, p, observed, target, action, feasible = min(proposals, key=lambda row: (row[0], row[1]))
    if mode != "stopping_only":
        assert max((F(p) - F(parent)) * (F(p) + F(parent) - 2 * F(q))
                   for q in (q_lower, q_upper)) <= 0
    return dict(probability=p, action=observed, fallback=False, target=target,
                action_interval=action, brier=score, intersection=feasible)
