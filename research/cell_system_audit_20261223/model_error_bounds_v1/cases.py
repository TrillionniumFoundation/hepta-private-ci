"""Predeclared grid and rejection inputs; no data-driven tuning."""
from fractions import Fraction as F
from itertools import product

LAMBDA = (F(0), F(1, 100), F(1))
ERROR_RATIOS = (F(0), F(1, 1000), F(1, 100), F(1, 10), F(1, 2), F(1))
TV = ERROR_RATIOS
DISCOUNTS = (F(0), F(1, 2), F(9, 10), F(99, 100), F(1))
HORIZONS = (0, 1, 2, 4, 8, 16, 32, 64)
ACTION_RATIOS = (F(1, 1000), F(1, 100), F(1, 10), F(1, 2))


def grid():
    for coefficient, ratio, tv, discount, horizon in product(
            LAMBDA, ERROR_RATIOS, TV, DISCOUNTS, HORIZONS):
        cap = F(4, 5) + coefficient
        yield coefficient, ratio, (cap, cap * ratio, tv, discount, horizon)


def rejections():
    base = (F(1), F(1, 10), F(1, 10), F(1, 2), 2)
    changes = (
        ("cap_float", 0, 1.0), ("cap_boolean", 0, True),
        ("cap_negative", 0, F(-1)), ("cap_above_limit", 0, F(2)),
        ("cap_input_bits", 0, F(1, 1 << 4096)),
        ("cost_error_float", 1, 0.1), ("cost_error_negative", 1, F(-1, 10)),
        ("cost_error_above_cap", 1, F(2)),
        ("tv_float", 2, 0.1), ("tv_negative", 2, F(-1, 10)), ("tv_above_one", 2, F(2)),
        ("discount_float", 3, 0.5), ("discount_boolean", 3, True),
        ("discount_negative", 3, F(-1, 10)), ("discount_above_one", 3, F(2)),
        ("horizon_boolean", 4, True), ("horizon_float", 4, 2.0),
        ("horizon_negative", 4, -1), ("horizon_above_limit", 4, 65),
    )
    for name, index, value in changes:
        args = list(base)
        args[index] = value
        yield name, "finite_error", tuple(args), "ValueError"
    action = (*base, F(1, 100), F(0))
    for name, index, value in (
            ("nominal_float", 5, 0.01), ("nominal_negative", 5, F(-1)),
            ("nominal_above_finite_cap", 5, F(2)),
            ("floor_float", 6, 0.1), ("floor_negative", 6, F(-1)),
            ("floor_above_cap", 6, F(2))):
        args = list(action)
        args[index] = value
        yield name, "action_bounds", tuple(args), "ValueError"
    # Valid 4096-bit inputs; computed q has a 4097-bit denominator.
    yield ("computed_q_bits", "finite_error",
           (F(1), F(0), F(1, 2), F(1, 1 << 4095), 1), "BudgetExceeded")

