"""Exact cost identities for R19. No learned performance or quality parameters."""
from dataclasses import dataclass
from fractions import Fraction


def q(value):
    """Only exact integer/rational inputs; bool and binary floats are rejected."""
    if type(value) is int:
        return Fraction(value)
    if type(value) is Fraction:
        return value
    raise TypeError("expected an exact int or Fraction")


def nonnegative(value):
    value = q(value)
    if value < 0:
        raise ValueError("cost must be nonnegative")
    return value


@dataclass(frozen=True)
class Episode:
    accepted: bool
    baseline: Fraction
    edit_before_decision: Fraction
    accepted_after_decision: Fraction
    rollback: Fraction
    actual_fallback: Fraction

    def __post_init__(self):
        if type(self.accepted) is not bool:
            raise TypeError("accepted must be a bool")
        for name in ("baseline", "edit_before_decision",
                     "accepted_after_decision", "rollback", "actual_fallback"):
            object.__setattr__(self, name, nonnegative(getattr(self, name)))


def direct_costs(episodes, baseline_fixed=0, edit_fixed=0):
    baseline = nonnegative(baseline_fixed)
    edit = nonnegative(edit_fixed)
    for x in episodes:
        baseline += x.baseline
        edit += x.edit_before_decision
        edit += (x.accepted_after_decision if x.accepted else
                 x.rollback + x.actual_fallback)
    return baseline, edit


def expanded_savings(episodes, baseline_fixed=0, edit_fixed=0):
    savings = nonnegative(baseline_fixed) - nonnegative(edit_fixed)
    for x in episodes:
        a = int(x.accepted)
        fallback_surcharge = x.actual_fallback - x.baseline
        savings += (a * (x.baseline - x.accepted_after_decision)
                    - x.edit_before_decision
                    - (1-a) * (x.rollback + fallback_surcharge))
    return savings


def homogeneous_delta(baseline, before, after, rollback, acceptance_probability):
    b, e, h, r = map(nonnegative, (baseline, before, after, rollback))
    p = q(acceptance_probability)
    if not 0 <= p <= 1:
        raise ValueError("probability must be in [0, 1]")
    # This specialization requires actual_fallback == baseline.
    return p * (b-h) - e - (1-p) * r


def critical_acceptance(baseline, before, after, rollback):
    b, e, h, r = map(nonnegative, (baseline, before, after, rollback))
    denominator = b-h+r
    # Since p is nonnegative, and e+r is nonnegative, this branch can
    # never yield strictly positive savings. It is not a reversed threshold.
    if denominator <= 0:
        return None
    return (e+r) / denominator


def first_strict_positive_reuse(extra_fixed_cost, delta):
    fixed = nonnegative(extra_fixed_cost)
    delta = q(delta)
    if delta <= 0:
        return None
    ratio = fixed / delta
    return ratio.numerator // ratio.denominator + 1


def cell_overhead(cells, fixed, per_cell, per_edge):
    if type(cells) is not int or cells < 1:
        raise ValueError("cells must be a positive integer")
    f, s, g = map(nonnegative, (fixed, per_cell, per_edge))
    return f+s*cells+g*cells*(cells-1)/2


def max_affordable_cells(budget, fixed, per_cell, per_edge):
    """Largest positive K with strict overhead < budget.

    Return 0 for no positive K; None if every positive K is feasible.
    Conditional count bound, not a quality or performance optimizer.
    """
    budget = q(budget)
    f, s, g = map(nonnegative, (fixed, per_cell, per_edge))
    def allowed(k):
        return cell_overhead(k, f, s, g) < budget
    if not allowed(1):
        return 0
    if s == 0 and g == 0:
        return None
    low, high = 1, 2
    while allowed(high):
        low, high = high, 2*high
    while high-low > 1:
        middle = (low+high)//2
        if allowed(middle):
            low = middle
        else:
            high = middle
    return low


def minimum_zero_failure_trials(epsilon, alpha, attempts):
    """One declared fresh-IID, fixed-candidate, union-bound policy only."""
    epsilon, alpha = q(epsilon), q(alpha)
    if not 0 < epsilon < 1 or not 0 < alpha < 1:
        raise ValueError("epsilon and alpha must be in (0, 1)")
    if type(attempts) is not int or attempts < 1:
        raise ValueError("attempts must be a positive integer")
    m, probability = 0, Fraction(1)
    while attempts*probability > alpha:
        m += 1
        probability *= 1-epsilon
    return m


def eligible_minimum(costs):
    """Empty eligible comparator set remains unidentified, not +infinity."""
    costs = [nonnegative(x) for x in costs]
    return min(costs) if costs else None
