"""A bounded h=0/1/2 adapter for discounted infinite-cost action intervals.

It calls the frozen finite planner once, adds an exact geometric tail, and
rechecks the action. It does not execute MEM, learn a model, or grant authority.
"""
from dataclasses import dataclass
from fractions import Fraction as F

from research.cell_system_audit_20261223.bounded_action_v1.bounded_action import plan as finite_plan
from research.cell_system_audit_20261223.finite_future_v1.finite_future import (
    BudgetExceeded, COST, HOLD, MAX_BITS,
)
from research.cell_system_audit_20261223.moment_future_v1.moment_future import _probability


POST_WORK_RESERVE = 40


@dataclass(frozen=True)
class DiscountedPlan:
    status: str
    action: int | None
    candidate: int
    lower: tuple
    upper: tuple
    candidate_gap_upper: F
    normalized_regret_upper: F | None
    # When action is None, these bounds describe only the diagnostic candidate,
    # conditional on its actual use with a uniform certificate at every step.
    repeated_regret_upper: F | None
    positive_mass: bool
    tail_lower: F
    tail_upper: F
    finite: object
    semantic_context: tuple
    counters: tuple


def plan(model, belief, memory, payload, future_steps=0, discount=F(1, 2), cost=COST,
         *, root_mass=F(1), epsilon=F(0), max_expansions=4096,
         max_nodes=100000, max_work=1000000):
    """Use one shared logical-work budget; any numeric/work failure returns no plan.

    A repeated-regret bound assumes this same correct model and a uniform bound
    at every actually committed step. It is not a bound for changing models.
    With action=None it is a hypothetical candidate diagnostic, not an issued
    action or a guarantee for any actual sequence of choices.
    """
    if (type(future_steps) is not int or future_steps not in (0, 1, 2)
            or type(max_work) is not int or not 1 <= max_work <= 1000000):
        raise ValueError("bounded horizon and shared logical-work budget")
    for value in (discount, cost, root_mass, epsilon):
        _probability(value)
    if discount == 1:
        raise ValueError("infinite discounted target requires discount below one")
    stats = dict(adapter_scalar_checks=0, adapter_comparisons=0,
                 geometric_terms=0, adapter_work_units=0, finite_work_units=0,
                 total_work_units=0, peak_checked_scalar_bits=0,
                 post_reserved_units=POST_WORK_RESERVE, post_used_units=0)

    def charge(kind, count=1):
        stats[kind] += count
        stats["adapter_work_units"] += count
        stats["total_work_units"] += count
        if stats["total_work_units"] > max_work:
            raise BudgetExceeded("discounted adapter shared logical work; no plan returned")

    def checked(value):
        charge("adapter_scalar_checks")
        size = max(value.numerator.bit_length(), value.denominator.bit_length())
        stats["peak_checked_scalar_bits"] = max(stats["peak_checked_scalar_bits"], size)
        if size > MAX_BITS:
            raise BudgetExceeded("discounted adapter checked bits; no plan returned")
        return value

    def compare():
        charge("adapter_comparisons")

    for value in (discount, cost, root_mass, epsilon):
        checked(value)
    cap, minimum = checked(F(4, 5) + cost), checked(2 * cost / 5)
    denominator = checked(1 - discount)
    if root_mass:
        power = checked(discount ** (future_steps + 1))
        charge("geometric_terms", future_steps + 1)
        series = checked(sum((discount ** j for j in range(future_steps + 1)), F(0)))
        finite_floor = checked(root_mass * minimum * series)
        tail_lower = checked(root_mass * power * minimum / denominator)
        tail_upper = checked(root_mass * power * cap / denominator)
    else:
        finite_floor = tail_lower = tail_upper = F(0)
    finite_budget = max_work - stats["total_work_units"] - POST_WORK_RESERVE
    if finite_budget < 1:
        raise BudgetExceeded("discounted adapter cannot reserve completion work; no plan returned")
    finite = finite_plan(model, belief, memory, payload, future_steps, discount, cost,
                         root_mass=root_mass, epsilon=F(0), max_expansions=max_expansions,
                         max_nodes=max_nodes, max_work=finite_budget, stop_when_decided=False)
    finite_stats = dict(finite.counters)
    stats["finite_work_units"] = finite_stats["work_units"]
    stats["total_work_units"] += finite_stats["work_units"]
    stats["peak_checked_scalar_bits"] = max(stats["peak_checked_scalar_bits"],
                                            finite_stats["peak_checked_scalar_bits"])
    before_post = stats["adapter_work_units"]
    context = (model, belief, memory, payload, future_steps, discount, cost, root_mass)
    if not root_mass:
        zero = (F(0),) * 3
        return DiscountedPlan("formal_zero", HOLD, HOLD, zero, zero, F(0), None,
                              None, False, F(0), F(0), finite, context,
                              tuple(sorted(stats.items())))
    lower, upper = [], []
    for lo, hi in zip(finite.lower, finite.upper, strict=True):
        compare()
        lower.append(checked(max(lo, finite_floor) + tail_lower))
        upper.append(checked(hi + tail_upper))
    candidate, minimum_index = 0, 0
    for index in (1, 2):
        compare()
        if upper[index] < upper[candidate]:
            candidate = index
        compare()
        if lower[index] < lower[minimum_index]:
            minimum_index = index
    gap = checked(upper[candidate] - lower[minimum_index])
    exact = True
    for index in range(3):
        if index == candidate:
            continue
        compare()
        exact &= (upper[candidate] < lower[index] if index < candidate
                  else upper[candidate] <= lower[index])
    if exact:
        status, action, regret = "exact_action", candidate, F(0)
    else:
        regret = checked(gap / root_mass)
        threshold = checked(epsilon * root_mass)
        compare()
        accepted = bool(epsilon) and gap <= threshold
        status, action = ("epsilon_action", candidate) if accepted else ("unresolved", None)
    repeated = checked(regret / denominator)
    stats["post_used_units"] = stats["adapter_work_units"] - before_post
    if stats["post_used_units"] > POST_WORK_RESERVE:
        raise ArithmeticError("completion exceeded its fixed work reservation")
    return DiscountedPlan(status, action, candidate, tuple(lower), tuple(upper), gap,
                          regret, repeated, True, tail_lower, tail_upper, finite,
                          context, tuple(sorted(stats.items())))
