"""Analytic controls; no training data or model calls."""
import copy
from fractions import Fraction as F
import math
import unittest
from exact_hull_entry_v1 import minimum_norm_entry, verify_entry_result, binary64_direction

class AnalyticControls(unittest.TestCase):
    def checked(self, rows, expected_point, expected_status):
        r = minimum_norm_entry(rows)
        self.assertEqual(r["status"], expected_status)
        self.assertEqual([F(x) for x in r["point_exact"]], list(expected_point))
        self.assertTrue(verify_entry_result(rows, r)["verified"])
        return r
    def test_single_vertex(self):
        self.checked([[3, 4]], [F(3), F(4)], "positive_direction")
    def test_opposite_vertices(self):
        r = self.checked([[-1, 0], [1, 0]], [F(0), F(0)], "zero_in_hull")
        self.assertEqual([F(x) for x in r["weights_exact"]], [F(1, 2), F(1, 2)])
    def test_zero_vertex_retained(self):
        self.checked([[0, 0], [2, 0], [1, 1]], [F(0), F(0)], "zero_in_hull")
    def test_duplicate_vertices(self):
        self.checked([[1, 2], [1, 2], [3, 4]], [F(1), F(2)], "positive_direction")
    def test_least_squares_counterexample(self):
        rows = [[1, 0], [-3, 1], [0, 2]]
        r = self.checked(rows, [F(1, 17), F(4, 17)], "positive_direction")
        self.assertEqual([F(x) for x in r["weights_exact"]], [F(13, 17), F(4, 17), F(0)])
        self.assertEqual(F(r["norm_squared_exact"]), F(1, 17))
        self.assertEqual(binary64_direction(rows, r)["status"], "positive_binary64_direction")
    def test_minor_face_deletion(self):
        rows = [[1, 0], [-1, 2], [-1, F(1, 10)]]
        r = self.checked(rows, [F(1, 401), F(20, 401)], "positive_direction")
        self.assertEqual([F(x) for x in r["weights_exact"]], [F(201, 401), F(0), F(200, 401)])
        self.assertTrue(any(e["kind"] == "face" and 1 in e["removed"] for e in r["history"]))
    def test_origin_inside_triangle(self):
        r = self.checked([[1, 0], [0, 1], [-1, -1]], [F(0), F(0)], "zero_in_hull")
        self.assertEqual([F(x) for x in r["weights_exact"]], [F(1, 3)] * 3)
    def test_full_shape_dependent_rows(self):
        original = [[1, 0], [-3, 1], [0, 2]]
        rows = [original[i % 3] + [0] * 52 for i in range(21)]
        r = self.checked(rows, [F(1, 17), F(4, 17)] + [F(0)] * 52, "positive_direction")
        self.assertEqual((r["rows"], r["dimension"]), (21, 54))
    def test_thin_dyadic_geometry(self):
        epsilon = F(1, 1 << 40)
        rows = [[1, 0], [-3, epsilon], [0, 2 * epsilon]]
        denominator = 16 + epsilon * epsilon
        r = self.checked(rows, [epsilon * epsilon / denominator, 4 * epsilon / denominator], "positive_direction")
        self.assertEqual(binary64_direction(rows, r)["status"], "positive_binary64_direction")
    def test_subnormal_conversion_loss_is_not_feasibility_claim(self):
        epsilon = F.from_float(float.fromhex("0x0.0000000000001p-1022"))
        rows = [[1, 0], [-1, epsilon]]
        denominator = 4 + epsilon * epsilon
        r = self.checked(rows, [epsilon * epsilon / denominator, 2 * epsilon / denominator], "positive_direction")
        converted = binary64_direction(rows, r)
        self.assertEqual(converted["status"], "conversion_lost_margin")
        self.assertEqual(converted["attempts"], 1)
        self.assertEqual(F(converted["minimum_group_product_exact"]), 0)
    def test_major_budget_returns_unknown(self):
        r = minimum_norm_entry([[1, 0], [-3, 1], [0, 2]], max_major=0)
        self.assertEqual((r["status"], r["reason"]), ("budget_exhausted", "major_cycle_budget"))
        self.assertNotIn("point_exact", r)
        with self.assertRaises(ValueError):
            verify_entry_result([[1, 0], [-3, 1], [0, 2]], r)
    def test_minor_budget_returns_unknown(self):
        r = minimum_norm_entry([[1, 0], [-3, 1]], max_minor=0)
        self.assertEqual((r["status"], r["reason"]), ("budget_exhausted", "minor_cycle_budget"))
    def test_bit_budget_returns_unknown(self):
        r = minimum_norm_entry([[F(1, 1 << 64), 1]], max_bits=16)
        self.assertEqual((r["status"], r["reason"]), ("budget_exhausted", "rational_bit_budget"))
    def test_invalid_inputs(self):
        cases = [[], [[True]], [[math.nan]], [[math.inf]], [[1], [1, 2]], [[0] * 55], [[0]] * 22]
        for rows in cases:
            with self.subTest(rows=str(rows)[:60]), self.assertRaises(ValueError):
                minimum_norm_entry(rows)
    def test_result_tampering_rejected(self):
        rows = [[1, 0], [-3, 1], [0, 2]]
        good = minimum_norm_entry(rows)
        for key, value in [("weights_exact", ["1", "0", "0"]), ("point_exact", ["0", "0"]),
                           ("norm_squared_exact", "0"), ("status", "zero_in_hull")]:
            bad = copy.deepcopy(good)
            bad[key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                verify_entry_result(rows, bad)
    def test_changed_input_rejected(self):
        good = minimum_norm_entry([[1, 0], [-3, 1], [0, 2]])
        with self.assertRaises(ValueError):
            verify_entry_result([[1, 0], [-3, 2], [0, 2]], good)

if __name__ == "__main__":
    unittest.main(verbosity=2)
