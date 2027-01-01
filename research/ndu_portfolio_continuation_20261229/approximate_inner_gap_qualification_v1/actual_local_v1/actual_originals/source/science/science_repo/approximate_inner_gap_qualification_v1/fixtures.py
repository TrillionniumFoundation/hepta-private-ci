"""Fixed 8 positive and 14 rejecting inputs; no construction at import."""

from dataclasses import replace
from fractions import Fraction

from approximate_inner_gap_v1 import CallerScope, GapInput

POSITIVE_IDS = tuple(f"P{i:02d}" for i in range(1, 9))
REJECTION_IDS = tuple(f"R{i:02d}" for i in range(1, 15))
CASE_IDS = POSITIVE_IDS + REJECTION_IDS
EXPECTED_FAILURES = {
    "R01": ("FRACTION_TYPE", 2, 1),
    "R02": ("SHAPE", 1, 0),
    "R03": ("SHAPE", 1, 0),
    "R04": ("EPSILON", 13, 13),
    "R05": ("EPSILON", 14, 14),
    "R06": ("GRADIENT_ORDER", 20, 20),
    "R07": ("WEIGHT_SUM", 25, 25),
    "R08": ("VALUE_ORDER", 17, 17),
    "R09": ("VALUE_RANGE", 16, 16),
    "R10": ("INPUT_BITS", 8, 7),
    "R11": ("OPERATION_BUDGET", 31, 30),
    "R12": ("FINAL_CALLBACK", 52, 52),
    "R13": ("DEADLINE", 0, 0),
    "R14": ("WEIGHT_DOMAIN", 19, 19),
}


def fixture(case_id):
    if case_id not in CASE_IDS:
        raise ValueError("CASE_ID")
    f = Fraction
    scope = CallerScope("synthetic_gap_v1", "declared_law", "declared_model",
                        "declared_fee", case_id, 0)
    value = GapInput(scope, f(4), f(0), (f(1, 2), f(1, 2)),
                     f(-3, 4), f(-1, 2), (f(1), f(-1)), (f(1), f(-1)))
    if case_id == "P01":
        value = replace(value, weights=(f(1),), gradient_lower=(f(-2),),
                        gradient_upper=(f(3),))
    elif case_id == "P02":
        value = replace(value, epsilon=f(1, 4), weights=(f(1, 4),) * 4,
                        value_lower=f(-1), model_value_upper=f(-1, 4),
                        gradient_lower=(f(-3), f(-2), f(-1), f(0)),
                        gradient_upper=(f(0), f(1), f(2), f(3)))
    elif case_id == "P03":
        pass
    elif case_id == "P04":
        value = replace(value, epsilon=f(1, 4), value_lower=f(-1),
                        gradient_lower=(f(-2), f(-4)),
                        gradient_upper=(f(-1), f(-3)))
    elif case_id == "P05":
        value = replace(value, weights=(f(0), f(1)), model_value_upper=f(-1, 4),
                        gradient_lower=(f(-1, 3), f(0)),
                        gradient_upper=(f(-1, 3), f(0)))
    elif case_id == "P06":
        value = replace(value, weights=(f(1, 3),) * 3,
                        gradient_lower=(f(2),) * 3, gradient_upper=(f(2),) * 3)
    elif case_id == "P07":
        d = 1 << 511
        a = f(d + 1, d)
        value = replace(value, epsilon=f(1, d), weights=(f(1, 4),) * 4,
                        value_lower=f(-1), gradient_lower=(a, -a, a, -a),
                        gradient_upper=(a, -a, a, -a))
    elif case_id == "P08":
        d = 1 << 509
        a = f((1 << 511) + 1, 1 << 511)
        b = f((1 << 510) - 1, (1 << 510) + 1)
        value = replace(value, epsilon=f(1, (1 << 511) - 1),
                        weights=(f(1, d), f(2, d), f(3, d), f(d - 6, d)),
                        value_lower=f(-1), gradient_lower=(-a, -b, -a, -b),
                        gradient_upper=(b, a, b, a))
    elif case_id == "R01":
        value = replace(value, payoff_range=1)
    elif case_id == "R02":
        value = replace(value, weights=(), gradient_lower=(), gradient_upper=())
    elif case_id == "R03":
        value = replace(value, weights=(f(1, 5),) * 5,
                        gradient_lower=(f(0),) * 5, gradient_upper=(f(0),) * 5)
    elif case_id == "R04":
        value = replace(value, epsilon=f(-1))
    elif case_id == "R05":
        value = replace(value, epsilon=f(3, 4))
    elif case_id == "R06":
        value = replace(value, gradient_lower=(f(2), f(-1)))
    elif case_id == "R07":
        value = replace(value, weights=(f(1, 2), f(1, 4)))
    elif case_id == "R08":
        value = replace(value, value_lower=f(-1, 4))
    elif case_id == "R09":
        value = replace(value, value_lower=f(-5))
    elif case_id == "R10":
        value = replace(value, gradient_upper=(f(1 << 512), f(-1)))
    elif case_id == "R14":
        value = replace(value, epsilon=f(1, 4), weights=(f(1, 8), f(7, 8)))
    return value
