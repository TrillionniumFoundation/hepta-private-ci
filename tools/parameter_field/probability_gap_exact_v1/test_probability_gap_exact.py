"""Frozen rational fixtures; run only after source freeze."""
from fractions import Fraction as F
import unittest

from probability_gap_exact import (
    recompute_candidate_gap, conditional_candidate_count_gap, _Budget,
    MAX_AXIS, MAX_INPUT_BITS, MAX_INTERMEDIATE_BITS, MAX_OPERATIONS,
)

DELTA = F(1, 10)
GATES = ((F(3, 4), F(1, 4)), (F(1, 4), F(3, 4)))
LABELS, WEIGHTS = (0, 1), (F(1, 2), F(1, 2))
PARENT = ((F(1, 2), F(1, 2)), (F(1, 2), F(1, 2)))
CANDIDATE = ((F(3, 4), F(1, 4)), (F(1, 4), F(3, 4)))
OLD_COUNTS = ((F(3, 8), F(1, 8)), (F(1, 8), F(3, 8)))
CURRENT_COUNTS = ((F(9, 20), F(1, 20)), (F(1, 20), F(9, 20)))
REPORTS, REJECTIONS = [], []


def record(report):
    REPORTS.append(report)
    return report


def fractions(rows):
    return tuple(tuple(F(value) for value in row) for row in rows)


class ExactGapTests(unittest.TestCase):
    def reject(self, name, function, *args):
        with self.assertRaises(ValueError):
            function(*args)
        REJECTIONS.append(name)

    def test_stale_parent_counts_false_zero_and_fresh_recomputation(self):
        parent = record(recompute_candidate_gap(PARENT, GATES, LABELS, WEIGHTS, DELTA))
        self.assertEqual(fractions(parent["raw_candidate_counts"]), OLD_COUNTS)
        current = record(recompute_candidate_gap(CANDIDATE, GATES, LABELS, WEIGHTS, DELTA))
        self.assertEqual(fractions(current["raw_candidate_counts"]), CURRENT_COUNTS)
        self.assertEqual(F(current["raw_gap"]), F(3, 25))
        self.assertEqual(F(current["mean_gap"]), F(3, 25))
        self.assertEqual(fractions(current["raw_gradient"]),
                         ((F(-3, 5), F(-1, 5)), (F(-1, 5), F(-3, 5))))
        stale = record(conditional_candidate_count_gap(CANDIDATE, OLD_COUNTS, 1, 0, DELTA))
        self.assertEqual(F(stale["conditional_raw_gap_upper"]), 0)
        self.assertTrue(stale["conditional_on_unverified_count_error"])
        for key in ("counts_source_verified", "counts_candidate_freshness_verified",
                    "count_l1_error_bound_verified", "declared_raw_weight_total_verified"):
            self.assertFalse(stale[key])
        charged = record(conditional_candidate_count_gap(CANDIDATE, OLD_COUNTS, 1, F(3, 10), DELTA))
        self.assertEqual(F(charged["conditional_raw_gap_upper"]), F(39, 50))
        self.assertGreaterEqual(F(charged["conditional_raw_gap_upper"]), F(current["raw_gap"]))

    def test_nonunit_gates_and_raw_weight_mean(self):
        b = ((F(1, 2), F(1, 2)),)
        report = record(recompute_candidate_gap(b, ((2,), (7,)), (0, 1), (3, 1), DELTA))
        self.assertEqual(fractions(report["raw_candidate_counts"]), ((F(3), F(1)),))
        self.assertEqual(fractions(report["raw_gradient"]), ((F(-6), F(-2)),))
        self.assertEqual(F(report["raw_weight_total"]), 4)
        self.assertEqual(F(report["raw_gap"]), F(8, 5))
        self.assertEqual(F(report["mean_gap"]), F(2, 5))
        conditional = record(conditional_candidate_count_gap(b, ((3, 1),), 4, 0, DELTA))
        self.assertEqual(F(conditional["conditional_mean_gap_upper"]), F(2, 5))

    def test_zero_weight_and_unused_basis(self):
        zero = record(recompute_candidate_gap(CANDIDATE, GATES, LABELS, (0, 0), DELTA))
        self.assertEqual(F(zero["raw_gap"]), 0)
        self.assertIsNone(zero["mean_gap"])
        self.assertEqual(zero["positive_weight_rows"], 0)
        self.assertTrue(zero["zero_weight_noop"])
        conditional = record(conditional_candidate_count_gap(PARENT, ((0, 0), (0, 0)), 0, 0, DELTA))
        self.assertEqual(F(conditional["conditional_raw_gap_upper"]), 0)
        self.assertIsNone(conditional["conditional_mean_gap_upper"])
        unused = record(recompute_candidate_gap(PARENT, ((7, 0),), (0,), (1,), DELTA))
        self.assertEqual(fractions(unused["raw_candidate_counts"])[1], (F(0), F(0)))
        self.assertEqual(fractions(unused["raw_gradient"])[1], (F(0), F(0)))
        self.assertEqual(F(unused["raw_gap"]), F(4, 5))

    def test_three_class_floor_optimum(self):
        b = ((F(4, 5), F(1, 10), F(1, 10)),)
        report = record(recompute_candidate_gap(b, ((7,),), (0,), (1,), DELTA))
        self.assertEqual(fractions(report["raw_gradient"]), ((F(-5, 4), F(0), F(0)),))
        self.assertEqual(F(report["raw_gap"]), 0)
        self.assertFalse(report["original_dataset_and_gate_source_verified"])
        self.assertFalse(report["encoder_or_gaussian_evaluation_performed"])
        self.assertEqual(len(report["candidate_sha256"]), 64)

    def test_conditional_count_l1_charge(self):
        b = ((F(1, 2), F(1, 2)),)
        report = record(conditional_candidate_count_gap(b, ((F(1, 2), F(1, 2)),), 1, 1, DELTA))
        self.assertEqual(F(report["approximate_raw_gap"]), 0)
        self.assertEqual(F(report["max_count_error_coefficient"]), F(4, 5))
        self.assertEqual(F(report["raw_l1_error_charge"]), F(4, 5))
        self.assertEqual(F(report["conditional_mean_gap_upper"]), F(4, 5))
        self.reject("impossible count mass", conditional_candidate_count_gap, b, ((0, 0),), 1, 0, DELTA)
        self.reject("negative count", conditional_candidate_count_gap, b, ((-1, 2),), 1, 0, DELTA)
        self.reject("negative error", conditional_candidate_count_gap, b, ((1, 0),), 1, -1, DELTA)
        self.reject("negative total", conditional_candidate_count_gap, b, ((0, 0),), -1, 1, DELTA)
        self.reject("noncanonical zero weight", conditional_candidate_count_gap, b, ((0, 0),), 0, 1, DELTA)
        self.reject("count shape", conditional_candidate_count_gap, b, ((1,),), 1, 0, DELTA)

    def test_scalar_and_domain_rejections(self):
        b = ((F(1, 2), F(1, 2)),)
        for value in (True, 0.5, "1/2"):
            bad = ((value, F(1, 2)),)
            self.reject("candidate type " + type(value).__name__, recompute_candidate_gap,
                        bad, ((1,),), (0,), (1,), DELTA)
        self.reject("float gate", recompute_candidate_gap, b, ((1.0,),), (0,), (1,), DELTA)
        self.reject("boolean label", recompute_candidate_gap, b, ((1,),), (True,), (1,), DELTA)
        self.reject("float weight", recompute_candidate_gap, b, ((1,),), (0,), (0.5,), DELTA)
        self.reject("float delta", recompute_candidate_gap, b, ((1,),), (0,), (1,), 0.1)
        self.reject("float count error", conditional_candidate_count_gap, b, ((1, 0),), 1, 0.0, DELTA)
        self.reject("off simplex", recompute_candidate_gap, ((F(1, 2), F(1, 3)),), ((1,),), (0,), (1,), DELTA)
        self.reject("below delta", recompute_candidate_gap, ((F(1, 20), F(19, 20)),), ((1,),), (0,), (1,), DELTA)
        self.reject("zero delta", recompute_candidate_gap, b, ((1,),), (0,), (1,), 0)
        self.reject("delta boundary", recompute_candidate_gap, b, ((1,),), (0,), (1,), F(1, 2))
        self.reject("negative gate", recompute_candidate_gap, b, ((-1,),), (0,), (1,), DELTA)
        self.reject("zero gate row", recompute_candidate_gap, b, ((0,),), (0,), (1,), DELTA)
        self.reject("negative weight", recompute_candidate_gap, b, ((1,),), (0,), (-1,), DELTA)
        self.reject("label range", recompute_candidate_gap, b, ((1,),), (2,), (1,), DELTA)
        self.reject("sample shape", recompute_candidate_gap, b, ((1,),), (0, 1), (1,), DELTA)
        self.reject("empty input", recompute_candidate_gap, b, (), (), (), DELTA)

    def test_resource_budgets(self):
        b = ((F(1, 2), F(1, 2)),)
        self.reject("input bits", recompute_candidate_gap, b, ((1,),), (0,),
                    (1 << MAX_INPUT_BITS,), DELTA)
        self.reject("axis budget", recompute_candidate_gap, tuple(b[0] for _ in range(MAX_AXIS + 1)),
                    ((1,),), (0,), (1,), DELTA)
        row = tuple(F(1, MAX_AXIS) for _ in range(MAX_AXIS))
        wide_b = tuple(row for _ in range(MAX_AXIS))
        wide_p = tuple(tuple(1 for _ in range(MAX_AXIS)) for _ in range(MAX_AXIS))
        self.reject("combined element budget", recompute_candidate_gap, wide_b, wide_p,
                    tuple(0 for _ in range(MAX_AXIS)), tuple(1 for _ in range(MAX_AXIS)),
                    F(1, 2 * MAX_AXIS))
        budget = _Budget()
        self.reject("intermediate preflight", budget.mul,
                    F(1, 1 << (MAX_INTERMEDIATE_BITS - 1)), F(1, 2))
        budget = _Budget()
        budget.operations = MAX_OPERATIONS
        self.reject("operation budget", budget.add, F(0), F(0))


if __name__ == "__main__":
    unittest.main()
