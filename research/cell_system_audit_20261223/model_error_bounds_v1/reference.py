"""Independent literal two-state probability and Bellman witnesses.

No import from bounds.py. This is a declared sensitivity construction, not MEM
trace data or a fitted observation model. It consumes only the frozen grid.
Policy observations are good/bad states only; cost is an evaluation statistic,
not a policy-visible reward. Visible costs would belong in the TV kernel.
"""
from fractions import Fraction as F


def good_bad(cap, cost_error, transition_error, discount, horizon):
    good, bad, weight, total = F(1), F(0), F(1), F(0)
    stage_rows = []
    for t in range(horizon + 1):
        stage = good * cost_error + bad * cap
        stage_rows.append((t, good, bad, weight, stage))
        total += weight * stage
        moved = good * transition_error
        good, bad = good - moved, bad + moved
        weight *= discount
        if good < 0 or bad < 0 or good + bad != 1:
            raise ArithmeticError("literal two-state mass conservation")
    return total, good, bad, weight, tuple(stage_rows)


def good_bad_infinite(cap, cost_error, transition_error, discount,
                      next_good, next_bad, next_discount):
    if discount == 1:
        raise ValueError("no infinite discounted witness at gamma=1")
    bad_value = cap / (1 - discount)
    # Solve the two explicit Bellman equations, not the closed mixture formula.
    good_value = (cost_error + discount * transition_error * bad_value) / (
        1 - discount * (1 - transition_error))
    if bad_value != cap + discount * bad_value:
        raise ArithmeticError("bad Bellman equation")
    if good_value != cost_error + discount * (
            (1 - transition_error) * good_value + transition_error * bad_value):
        raise ArithmeticError("good Bellman equation")
    remainder = next_discount * (next_good * good_value + next_bad * bad_value)
    return good_value, remainder


def two_error_actions(cap, error):
    if not 0 < error <= cap / 2:
        raise ValueError("nontrivial bounded counterexample")
    nominal = (error, error, cap)
    actual = (2 * error, F(0), cap)
    choice = min(range(3), key=nominal.__getitem__)
    differences = tuple(abs(a - b) for a, b in zip(actual, nominal, strict=True))
    return nominal, actual, choice, differences, actual[choice] - min(actual)

