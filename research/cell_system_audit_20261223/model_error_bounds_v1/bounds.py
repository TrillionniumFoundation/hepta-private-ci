"""Conditional sensitivity bounds, not an estimator or a planning/action API.

All quantities are exact Fractions. Bit limits cover inputs and checked results,
not every Fraction temporary, machine instruction, RAM byte or wall interval.
"""
from dataclasses import dataclass
from fractions import Fraction as F

MAX_BITS, MAX_HORIZON = 4096, 64
MAX_CAP = F(9, 5)


class BudgetExceeded(ValueError):
    pass


def _checked(value):
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise BudgetExceeded("computed scalar exceeds the checkpoint bit limit")
    return value


def _fraction(value, label, low, high):
    if type(value) is not F:
        raise ValueError(label + " must be an exact Fraction")
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ValueError(label + " input exceeds the bit limit")
    if not low <= value <= high:
        raise ValueError(label + " is out of range")


def _arguments(cap, cost_error, transition_error, discount, horizon):
    _fraction(cap, "cost cap", F(0), MAX_CAP)
    _fraction(cost_error, "uniform conditional cost error", F(0), cap)
    for value, label in ((transition_error, "uniform conditional TV"),
                         (discount, "discount")):
        _fraction(value, label, F(0), F(1))
    if type(horizon) is not int or not 0 <= horizon <= MAX_HORIZON:
        raise ValueError("horizon must be an integer in 0..64")


def _geometric(q, horizon):
    power = _checked(q ** (horizon + 1))
    if q == 1:
        return F(horizon + 1), power
    return _checked(_checked(1 - power) / _checked(1 - q)), power


def _weighted(discount, horizon):
    # Only a linear comparison bound; the principal bound uses a closed sum.
    power, total = F(1), F(0)
    for t in range(horizon + 1):
        total = _checked(total + _checked(t * power))
        power = _checked(power * discount)
    return total


@dataclass(frozen=True)
class FiniteError:
    error: F
    linear_upper: F
    tighter_linear_upper: F


def finite_error(cap, cost_error, transition_error, discount, horizon):
    """H future stages plus current. Gamma=1 is legal for this finite target."""
    _arguments(cap, cost_error, transition_error, discount, horizon)
    q = _checked(discount * _checked(1 - transition_error))
    total, _ = _geometric(discount, horizon)
    shared, _ = _geometric(q, horizon)
    span = _checked(cap - cost_error)
    error = _checked(_checked(cap * total) - _checked(span * shared))
    weight = _weighted(discount, horizon)
    base = _checked(cost_error * total)
    linear = _checked(base + _checked(_checked(cap * transition_error) * weight))
    tighter = _checked(base + _checked(_checked(span * transition_error) * weight))
    return FiniteError(error, linear, tighter)


@dataclass(frozen=True)
class InfiniteError:
    error: F
    remaining_error: F
    linear_upper: F
    maximum_tail: F


def infinite_error(cap, cost_error, transition_error, discount, horizon):
    """Includes a model-error remainder, distinct from an optimal-value tail."""
    _arguments(cap, cost_error, transition_error, discount, horizon)
    if discount == 1:
        raise ValueError("infinite target requires discount below one")
    q = _checked(discount * _checked(1 - transition_error))
    d, shared_d = _checked(1 - discount), _checked(1 - q)
    span = _checked(cap - cost_error)
    error = _checked(_checked(cap / d) - _checked(span / shared_d))
    _, power = _geometric(discount, horizon)
    _, shared_power = _geometric(q, horizon)
    maximum = _checked(_checked(cap * power) / d)
    remainder = _checked(maximum - _checked(_checked(span * shared_power) / shared_d))
    linear = _checked(_checked(cost_error / d) +
                      _checked(_checked(_checked(cap * discount) * transition_error) /
                               _checked(d * d)))
    return InfiniteError(error, remainder, linear, maximum)


@dataclass(frozen=True)
class ActionBounds:
    finite_regret: F
    tail_width: F
    infinite_regret: F
    recurring_regret: F


def action_bounds(cap, cost_error, transition_error, discount, horizon,
                  nominal_regret, stage_floor=F(0)):
    """Assumed uniform errors, a nominal finite certificate, and optional floor.

    The return neither verifies those assumptions nor selects an action.
    Recurring regret additionally requires the same model and valid certificate
    at every actually reached history, with confirmed state transitions.
    """
    _arguments(cap, cost_error, transition_error, discount, horizon)
    if discount == 1:
        raise ValueError("infinite action/recurring target requires discount below one")
    total, power = _geometric(discount, horizon)
    _fraction(nominal_regret, "nominal finite regret", F(0), _checked(cap * total))
    _fraction(stage_floor, "common true cost floor", F(0), cap)
    error = finite_error(cap, cost_error, transition_error, discount, horizon).error
    finite = _checked(nominal_regret + _checked(2 * error))
    tail = _checked(_checked(_checked(cap - stage_floor) * power) / _checked(1 - discount))
    infinite = _checked(finite + tail)
    return ActionBounds(finite, tail, infinite, _checked(infinite / _checked(1 - discount)))

