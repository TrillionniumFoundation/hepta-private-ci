"""Bounded continuous hold policies with a pathwise, non-replenishing risk ledger.

This module emits actions and a mathematical ledger. It does not execute an
owner action or observe physical time. Its global risk guarantee requires the
declared continuous hold/gating semantics and fixed original model.
"""

from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
import math

from outward_decimal import Outward, encode, rational
from bounded_risk_floor import bounded_risk_floor
from risk_projection import project_box_halfspace


def _first_integral(arithmetic, diffusion, constant, sa, sb):
    if sa == sb:
        return arithmetic.zero
    sqrt_a = arithmetic.sqrt(arithmetic.point(sa))
    sqrt_b = arithmetic.zero if sb == 0 else arithmetic.sqrt(arithmetic.point(sb))
    denominator = arithmetic.mul(arithmetic.sqrt(arithmetic.point(diffusion)),
                                 arithmetic.add(sqrt_a, sqrt_b))
    singular = arithmetic.div(arithmetic.point(2*(sa-sb)), denominator)
    return arithmetic.add(singular, arithmetic.point(constant*(sa-sb)))


def gradient_integral(beta, diffusion, reset, refractory, cap, root_duration,
                      remaining_start, remaining_end, *, resource_weight=1,
                      precision=100):
    """Enclose integral of the proved global risk-gradient bound.

    The bound is max(1/sqrt(D*s)+k, H), H=1/a+d_plus/(6*D),
    k=d_minus/D, d=beta-cap. The single-event root uses only the first term.
    """
    b, d, a, r, u, duration, sa, sb = [
        rational(x) for x in (beta, diffusion, reset, refractory, cap,
                             root_duration, remaining_start, remaining_end)]
    if d <= 0 or a <= 0 or r <= 0 or u < 0 or duration < 0:
        raise ValueError("positive physical parameters and nonnegative cap/duration required")
    if not 0 <= sb <= sa <= duration:
        raise ValueError("ordered remaining times within the unchanged root duration required")
    if type(resource_weight) is not int or not 0 <= resource_weight <= 1_000_000:
        raise ValueError("bounded nonnegative integer resource weight required")
    arithmetic = Outward(precision)
    drift = b-u
    k = max(Fraction(0), -drift)/d
    high = 1/a + max(Fraction(0), drift)/(6*d)
    cut = None
    if resource_weight == 0 or sa == sb:
        value, regime = arithmetic.zero, "zero"
    elif duration <= r:
        value = _first_integral(arithmetic, d, k, sa, sb)
        regime = "single_event"
    elif high <= k:
        value = _first_integral(arithmetic, d, k, sa, sb)
        regime = "first_only"
    else:
        cut = 1/(d*(high-k)**2)
        if sa <= cut:
            value = _first_integral(arithmetic, d, k, sa, sb)
            regime = "first_only"
        elif sb >= cut:
            value = arithmetic.point(high*(sa-sb))
            regime = "constant"
        else:
            value = arithmetic.add(_first_integral(arithmetic, d, k, cut, sb),
                                   arithmetic.point(high*(sa-cut)))
            regime = "crossing"
    if not 0 <= value[0] <= value[1]:
        raise ArithmeticError("invalid gradient-integral enclosure")
    return dict(interval=encode(value), regime=regime, high_exact=str(high),
                first_constant_exact=str(k), cutoff_exact=None if cut is None else str(cut))


def _binary64_cap(value):
    exact = rational(value)
    try:
        converted = float(exact)
    except (OverflowError, ValueError) as exc:
        raise ValueError("cap must be an exactly executable finite binary64") from exc
    if exact < 0 or not math.isfinite(converted) or Fraction.from_float(converted) != exact:
        raise ValueError("cap must be an exactly executable nonnegative binary64")
    return exact


def _round_toward_upper(exact, upper):
    value = float(exact)
    if Fraction.from_float(value) < exact:
        value = math.nextafter(value, math.inf)
    stored = Fraction.from_float(value)
    if not math.isfinite(value) or not -upper <= exact <= stored <= upper:
        raise ArithmeticError("binary64 rounding violated the original actuator interval")
    return value, stored


class HoldBudget:
    """Finite fixed absolute grid and an atomic, non-replenishing risk ledger."""

    def __init__(self, problem, upper_actions, epsilon, absolute_grid, root_delta,
                 *, precision=100):
        if type(absolute_grid) is not list or not 1 <= len(absolute_grid) <= 4097:
            raise ValueError("one to 4097 fixed absolute grid endpoints required")
        grid = tuple(rational(t) for t in absolute_grid)
        if any(a >= b for a, b in zip(grid[:-1], grid[1:])):
            raise ValueError("absolute grid must be strictly increasing")
        eps, delta = rational(epsilon), rational(root_delta)
        if not 0 <= eps <= 1 or delta < 0:
            raise ValueError("original epsilon and nonnegative root delta required")
        if type(upper_actions) is not list:
            raise ValueError("one exactly executable cap per cell required")
        caps = tuple(_binary64_cap(u) for u in upper_actions)
        frozen_problem = deepcopy(problem)
        floor = bounded_risk_floor(frozen_problem, list(caps), precision=precision)
        duration = rational(frozen_problem["duration"])
        if grid[-1]-grid[0] != duration:
            raise ValueError("absolute grid span must equal the unchanged root duration")
        floor_lo, floor_hi = [rational(Decimal(x)) for x in floor["risk_minimum"]]
        if floor_hi > eps:
            raise ValueError("minimum-risk upper bound exceeds epsilon; no hold admission")
        rows = []
        for left, right in zip(grid[:-1], grid[1:]):
            row = []
            for cell, cap, weight in zip(frozen_problem["cells"], caps,
                                         frozen_problem["resource_weights"]):
                row.append(gradient_integral(
                    cell["beta"], cell["diffusion"], cell["reset"], cell["refractory"],
                    cap, duration, grid[-1]-left, grid[-1]-right,
                    resource_weight=weight, precision=precision))
            rows.append(tuple(row))
        self._grid, self._caps = grid, caps
        self._epsilon, self._delta = eps, delta
        self._floor, self._floor_lo, self._floor_hi = floor, floor_lo, floor_hi
        self._coefficients = tuple(rows)
        self._metric = tuple(1/(2*rational(c["diffusion"])) for c in frozen_problem["cells"])
        self._initial_balance = eps-floor_hi
        self._balance, self._step = self._initial_balance, 0

    def snapshot(self):
        return dict(step=self._step, balance_exact=str(self._balance),
                    initial_balance_exact=str(self._initial_balance),
                    spent_exact=str(self._initial_balance-self._balance),
                    epsilon_exact=str(self._epsilon), root_delta_exact=str(self._delta),
                    absolute_grid_exact=[str(t) for t in self._grid],
                    caps_exact=[str(u) for u in self._caps],
                    minimum_risk_interval=self._floor["risk_minimum"].copy(),
                    completed=self._step == len(self._grid)-1)

    def coefficient_rows(self):
        return deepcopy(self._coefficients)

    def advance(self, absolute_time, nominal, allowance):
        """Validate, project, round, debit actual stored action, then advance.

        Calling this method is not evidence of actual physical time or execution.
        """
        now, limit = rational(absolute_time), rational(allowance)
        if self._step == len(self._grid)-1:
            raise ValueError("fixed root horizon is already complete")
        if now != self._grid[self._step]:
            raise ValueError("stale or displaced absolute hold time")
        if not 0 <= limit <= self._balance:
            raise ValueError("allowance exceeds the non-replenishing balance")
        if type(nominal) is not list or len(nominal) != len(self._caps):
            raise ValueError("one finite nominal action per cell required")
        wanted = [rational(x) for x in nominal]
        row = self._coefficients[self._step]
        coefficients = [rational(Decimal(item["interval"][1])) for item in row]
        bound = limit-sum((c*u for c, u in zip(coefficients, self._caps)), Fraction(0))
        projection = project_box_halfspace(
            wanted, [-u for u in self._caps], list(self._caps), list(self._metric),
            [-c for c in coefficients], bound)
        if projection["status"] != "optimal":
            raise ArithmeticError("upper action was lost from a feasible hold problem")
        exact = [Fraction(x) for x in projection["action"]]
        stored = [_round_toward_upper(a, u) for a, u in zip(exact, self._caps)]
        action, actual = [v[0] for v in stored], [v[1] for v in stored]
        charge = sum((c*(u-a) for c, u, a in zip(coefficients, self._caps, actual)), Fraction(0))
        if not 0 <= charge <= limit <= self._balance:
            raise ArithmeticError("rounded action violated exact risk debit")
        after = self._balance-charge
        result = dict(step=self._step, absolute_start_exact=str(now),
                      absolute_end_exact=str(self._grid[self._step+1]),
                      epsilon_exact=str(self._epsilon), root_delta_exact=str(self._delta),
                      action=action, action_exact=[str(x) for x in actual],
                      nominal_exact=[str(x) for x in wanted], projection=projection,
                      coefficient_upper_exact=[str(c) for c in coefficients],
                      allowance_exact=str(limit), charge_exact=str(charge),
                      balance_before_exact=str(self._balance), balance_after_exact=str(after),
                      execution_semantics="hold while active; gate off refractory; resume same held action at release",
                      physical_execution_observed=False, owner_writes=0)
        self._balance, self._step = after, self._step+1
        return result
