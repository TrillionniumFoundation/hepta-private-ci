"""Frozen synthetic functional cases for rational acceptance v1."""

from decimal import Decimal, localcontext
from fractions import Fraction as F
import unittest

import probability_interval_acceptance as target

CALLS = {"attempted": 0, "returned": 0, "rejected": 0}
OBSERVATIONS = {}


def check(*args, **kwargs):
    CALLS["attempted"] += 1
    try:
        result = target.check_update(*args, **kwargs)
    except ValueError:
        CALLS["rejected"] += 1
        raise
    CALLS["returned"] += 1
    return result


def value(report, key):
    item = report[key]
    return F(int(item["numerator"]), int(item["denominator"]))


def decimal_fraction(number):
    return Decimal(number.numerator) / Decimal(number.denominator)


class IntervalAcceptanceTests(unittest.TestCase):
    def test_01_log_intervals(self):
        rows = []
        with localcontext() as ctx:
            ctx.prec = 100
            for number in (F(1), F(2**40), F(1, 2**40), F(3, 2), F(7, 5)):
                low, high = target.log_interval(number)
                reference = decimal_fraction(number).ln()
                self.assertLessEqual(decimal_fraction(low), reference)
                self.assertGreaterEqual(decimal_fraction(high), reference)
                self.assertLess(high - low, F(1, 10**20))
                rows.append({"input": str(number), "width": str(high - low)})
        self.assertEqual(target.log_interval(1), (F(0), F(0)))
        OBSERVATIONS["log_intervals"] = rows

    def test_02_true_count_improvement(self):
        report = check([[F(1, 2)] * 2], [[F(3, 4), F(1, 4)]], [[1, 0]])
        self.assertTrue(report["conditional_nonincrease_lower_bound_nonnegative"])
        lower = value(report, "conditional_nll_gain_lower")
        self.assertGreater(lower, 0)
        with localcontext() as ctx:
            ctx.prec = 100
            self.assertLessEqual(decimal_fraction(lower), Decimal("1.5").ln())
        self.assertEqual(value(report, "all_input_normalized_probability_floor"), F(1, 2))
        self.assertFalse(report["count_origin_verified"])
        OBSERVATIONS["exact_counts"] = report

    def test_03_untrusted_count_error(self):
        report = check([[F(1, 2)] * 2], [[F(3, 4), F(1, 4)]], [[1, 0]], 2)
        self.assertFalse(report["conditional_nonincrease_lower_bound_nonnegative"])
        self.assertLess(value(report, "conditional_nll_gain_lower"), 0)
        with localcontext() as ctx:
            ctx.prec = 100
            self.assertLess(Decimal("0.5").ln(), 0)
        OBSERVATIONS["opposite_label_counts_with_l1_two"] = report

    def test_04_stored_rows_and_global_normalization(self):
        parent = [[F(1, 2), F(1, 2)], [F(1, 3), F(2, 3)]]
        candidate = [[F(3, 4), F(13, 50)], [F(1, 3), F(3, 4)]]
        report = check(parent, candidate, [[1, 0], [0, 0]])
        floor = value(report, "all_input_normalized_probability_floor")
        self.assertEqual(floor, F(12, 25))
        for p in ([F(1), F(0)], [F(0), F(1)], [F(1, 4), F(3, 4)]):
            old = [sum(p[j] * parent[j][v] for j in range(2)) for v in range(2)]
            new = [sum(p[j] * candidate[j][v] for j in range(2)) for v in range(2)]
            for old_v, new_v in zip(old, new):
                self.assertGreaterEqual(new_v / sum(new), floor * old_v / sum(old))
        with localcontext() as ctx:
            ctx.prec = 100
            self.assertLessEqual(
                decimal_fraction(value(report, "conditional_nll_gain_lower")),
                decimal_fraction(F(150, 101)).ln(),
            )
        OBSERVATIONS["nonunit_rows"] = report

    def test_05_multibasis_and_rejections(self):
        parent = [[F(1, 3)] * 3, [F(1, 3)] * 3]
        candidate = [[F(1, 2), F(1, 4), F(1, 4)], [F(1, 4), F(1, 2), F(1, 4)]]
        counts = [[F(3, 10), F(1, 5), F(0)], [F(3, 10), F(1, 5), F(0)]]
        report = check(parent, candidate, counts)
        self.assertTrue(report["conditional_nonincrease_lower_bound_nonnegative"])
        self.assertEqual(value(report, "all_input_normalized_probability_floor"), F(3, 4))
        OBSERVATIONS["multibasis_zero_label_column"] = report
        bad = [
            ([[0.5, 0.5]], [[F(1, 2)] * 2], [[1, 0]], 0),
            ([[F(1, 2)] * 2], [[1, 0]], [[1, 0]], 0),
            ([[F(1, 2)] * 2], [[F(1, 2)] * 2], [[0, 0]], 0),
            ([[F(1, 2)] * 2], [[F(1, 2)] * 2], [[1, 0]], -1),
            ([[F(1, 2)] * 2], [[F(1, 2)] * 2], [[1, 0]], 3),
            ([[F(1, 2)] * 2], [[F(1, 2)] * 2], [[True, 0]], 0),
            ([[F(1, 1 << 513), 1]], [[F(1, 2)] * 2], [[1, 0]], 0),
            ([[F(1, 257)] * 257], [[F(1, 257)] * 257], [[1] + [0] * 256], 0),
            ([[F(1, 2)] * 2], [[F(1, 2)] * 2, [1]], [[1, 0]], 0),
        ]
        for args in bad:
            with self.assertRaises(ValueError):
                check(*args)

