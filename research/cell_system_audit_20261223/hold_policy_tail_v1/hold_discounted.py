"""Tighten one bounded discounted result with a legal fixed-policy upper bound."""

from dataclasses import dataclass
from fractions import Fraction as F

from research.cell_system_audit_20261223.discounted_tail_v1.discounted_tail import (
    plan as generic_plan,
)
from research.cell_system_audit_20261223.finite_future_v1.finite_future import (
    BudgetExceeded, COST, HOLD, MAX_BITS,
)
from research.cell_system_audit_20261223.moment_future_v1.moment_future import _probability
from research.cell_system_audit_20261223.hold_policy_tail_v1.hold_policy import evaluate


POST_RESERVE = 64


@dataclass(frozen=True)
class HoldDiscountedPlan:
    status: str
    action: int | None
    candidate: int
    lower: tuple
    upper: tuple
    candidate_gap_upper: F
    normalized_regret_upper: F | None
    repeated_regret_upper: F | None
    positive_mass: bool
    generic: object
    hold: object
    semantic_context: tuple
    counters: tuple


def plan(model, belief, memory, payload, future_steps=0, discount=F(1, 2), cost=COST,
         *, root_mass=F(1), epsilon=F(0), max_expansions=4096,
         max_nodes=100000, max_work=1000000):
    """No partial plan on numeric/work rejection; unresolved carries no action.

    Tighter bounds are relative to the retained generic subcall. Analytic work
    leaves less of the same total budget for that subcall; no equal-total-budget
    dominance over a standalone generic planner is asserted.
    """
    if type(max_work) is not int or not 1 <= max_work <= 1000000:
        raise ValueError("one bounded shared logical-work budget")
    if type(future_steps) is not int or future_steps not in (0, 1, 2):
        raise ValueError("bounded finite planning horizon")
    for value in (discount, cost, root_mass, epsilon):
        _probability(value)
    if max_work <= POST_RESERVE:
        raise BudgetExceeded("cannot reserve completion work; no plan returned")
    hold = evaluate(model, belief, memory, payload, discount, cost,
                    root_mass=root_mass, max_work=max_work-POST_RESERVE)
    hold_stats = dict(hold.counters)
    remaining = max_work - POST_RESERVE - hold_stats["work_units"]
    if remaining < 1:
        raise BudgetExceeded("no remaining finite work budget; no plan returned")
    generic = generic_plan(model, belief, memory, payload, future_steps, discount, cost,
                           root_mass=root_mass, epsilon=F(0), max_expansions=max_expansions,
                           max_nodes=max_nodes, max_work=remaining)
    generic_stats = dict(generic.counters)
    stats = dict(hold_work_units=hold_stats["work_units"],
                 generic_budget=remaining,
                 generic_work_units=generic_stats["total_work_units"],
                 post_work_units=0, post_reserved_units=POST_RESERVE,
                 scalar_checks=0, comparisons=0,
                 total_work_units=hold_stats["work_units"] + generic_stats["total_work_units"],
                 peak_checked_scalar_bits=max(hold_stats["peak_checked_scalar_bits"],
                                               generic_stats["peak_checked_scalar_bits"]))

    def charge(kind):
        stats[kind] += 1
        stats["post_work_units"] += 1
        stats["total_work_units"] += 1
        if stats["post_work_units"] > POST_RESERVE or stats["total_work_units"] > max_work:
            raise BudgetExceeded("fixed-policy adapter completion budget; no plan returned")

    def checked(value):
        charge("scalar_checks")
        bits = max(value.numerator.bit_length(), value.denominator.bit_length())
        stats["peak_checked_scalar_bits"] = max(stats["peak_checked_scalar_bits"], bits)
        if bits > MAX_BITS:
            raise BudgetExceeded("fixed-policy adapter checked bits; no plan returned")
        return value

    context = (model, belief, memory, payload, future_steps, discount, cost, root_mass)
    if generic.semantic_context != context:
        raise ArithmeticError("generic semantic context changed")
    if not root_mass:
        zero = (F(0),)*3
        return HoldDiscountedPlan("formal_zero", HOLD, HOLD, zero, zero, F(0), None,
                                  None, False, generic, hold, context,
                                  tuple(sorted(stats.items())))
    lower, upper = generic.lower, []
    for lo, old, policy in zip(lower, generic.upper, hold.costs, strict=True):
        charge("comparisons")
        value = checked(min(old, policy))
        charge("comparisons")
        if value < lo:
            raise ArithmeticError("fixed-policy upper lies below valid lower")
        upper.append(value)
    candidate, minimum_index = 0, 0
    for index in (1, 2):
        charge("comparisons")
        if upper[index] < upper[candidate]:
            candidate = index
        charge("comparisons")
        if lower[index] < lower[minimum_index]:
            minimum_index = index
    gap = checked(upper[candidate]-lower[minimum_index])
    exact = True
    for index in range(3):
        if index == candidate:
            continue
        charge("comparisons")
        exact &= (upper[candidate] < lower[index] if index < candidate
                  else upper[candidate] <= lower[index])
    if exact:
        status, action, regret = "exact_action", candidate, F(0)
    else:
        regret = checked(gap/root_mass)
        threshold = checked(epsilon*root_mass)
        charge("comparisons")
        accepted = bool(epsilon) and gap <= threshold
        status, action = ("epsilon_action", candidate) if accepted else ("unresolved", None)
    repeated = checked(regret/checked(1-discount))
    return HoldDiscountedPlan(status, action, candidate, tuple(lower), tuple(upper), gap,
                              regret, repeated, True, generic, hold, context,
                              tuple(sorted(stats.items())))
