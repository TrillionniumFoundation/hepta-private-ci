"""Five predeclared synthetic bridge cases; construction only when requested."""
from fractions import Fraction as F


CASE_NAMES = ("one_basis", "two_basis", "zero_weight", "precision_inconclusive",
              "reference_budget_inconclusive")
EXPECTED_STATUSES = {
    "one_basis": "gap_passed",
    "two_basis": "gap_passed",
    "zero_weight": "zero_weight_noop",
    "precision_inconclusive": "inconclusive_count_precision",
    "reference_budget_inconclusive": "inconclusive_reference",
}


def frozen_cases():
    one = {
        "name": "one_basis",
        "centers": ((F(0),),), "masses": (F(1),), "width": F(1),
        "initial": ((F(1, 2), F(1, 2)),),
        "xs": ((F(0),), (F(0),), (F(0),)),
        "labels": (0, 0, 1), "weights": (F(1), F(1), F(1)),
        "row_ids": ("a0", "a1", "a2"), "shards": ((0, 1), (2,)),
        "delta": F(1, 8), "retention": F(1, 2), "epsilon": F(1, 128),
        "storage_bits": 53, "update_cap": 32, "reference_work_limit": 2000000,
    }
    two = {
        "name": "two_basis",
        "centers": ((F(-1),), (F(1),)), "masses": (F(1), F(1)), "width": F(1),
        "initial": ((F(1, 2), F(1, 2)), (F(1, 2), F(1, 2))),
        "xs": ((F(-1),), (F(1),)), "labels": (0, 1), "weights": (F(1), F(1)),
        "row_ids": ("b0", "b1"), "shards": ((0,), (1,)),
        "delta": F(1, 8), "retention": F(1, 2), "epsilon": F(1, 128),
        "storage_bits": 53, "update_cap": 32, "reference_work_limit": 2000000,
    }
    zero = dict(one, name="zero_weight", weights=(F(0), F(0), F(0)), update_cap=0)
    precision = dict(two, name="precision_inconclusive", epsilon=F(1, 1 << 220),
                     update_cap=1)
    budget = dict(two, name="reference_budget_inconclusive", reference_work_limit=1,
                  update_cap=1)
    return (one, two, zero, precision, budget)

