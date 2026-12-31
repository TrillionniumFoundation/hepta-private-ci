"""Nine analytic controls; only the Python standard library is required."""
import math
import unittest
from fractions import Fraction as F
from exact_saved_qcqp_bound_v1 import build_problem, verify_qcqp_bound


def rational(value):
    return F(int(value["numerator"]), int(value["denominator"]))


def factor(a):
    if len(a) == 1:
        s = math.sqrt(a[0][0])
        return [[s]], [[1.0 / s]]
    p = math.sqrt(a[0][0])
    q = a[1][0] / p
    r = math.sqrt(a[1][1] - q * q)
    return [[p, 0.0], [q, r]], [[1.0 / p, 0.0], [-q / (p * r), 1.0 / r]]


class SavedMomentBoundTests(unittest.TestCase):
    def setUp(self):
        self.grams = [[[1.0]]]
        self.cross = [[1.0]]
        self.lower, self.inverse = factor([[2.0]])

    def check_one(self, weight, multiplier=0.0):
        return verify_qcqp_bound(
            self.grams, self.cross, 1.0, [weight], [multiplier],
            self.lower, self.inverse,
        )

    def test_exact_stationary_optimum(self):
        result = self.check_one(0.5)
        self.assertTrue(result["bound_valid_for_saved_coefficients"])
        self.assertEqual(rational(result["objective"]), F(-1, 2))
        self.assertEqual(rational(result["objective_gap_upper_bound"]), 0)

    def test_known_nonstationary_gap(self):
        result = self.check_one(0.0)
        self.assertTrue(result["bound_valid_for_saved_coefficients"])
        self.assertGreaterEqual(rational(result["objective_gap_upper_bound"]), F(1, 2))

    def test_infeasible_point(self):
        result = self.check_one(3.0)
        self.assertFalse(result["stored_moment_feasible"])
        self.assertFalse(result["bound_valid_for_saved_coefficients"])

    def test_bad_inverse_proposal(self):
        result = verify_qcqp_bound(
            self.grams, self.cross, 1.0, [0.5], [0.0], self.lower, [[0.0]],
        )
        self.assertFalse(result["bound_valid_for_saved_coefficients"])
        self.assertIn("curvature_failure", result)

    def test_indefinite_lagrangian(self):
        result = verify_qcqp_bound([[[-4.0]]], self.cross, 1.0, [0.0], [0.0], [[1.0]], [[1.0]])
        self.assertFalse(result["bound_valid_for_saved_coefficients"])
        self.assertIn("curvature_failure", result)

    def test_negative_multiplier(self):
        with self.assertRaises(ValueError):
            self.check_one(0.5, -0.1)

    def test_boolean_multiplier(self):
        with self.assertRaises(ValueError):
            self.check_one(0.5, False)

    def test_off_diagonal_known_optimum(self):
        lower, inverse = factor([[2.5, 1.0], [1.0, 3.5]])
        result = verify_qcqp_bound(
            [[[2.0, 1.0], [1.0, 3.0]]], [[1.0, 0.5]], 0.5,
            [0.25, 0.125], [0.0], lower, inverse,
        )
        gap = rational(result["objective"]) + F(25, 62)
        self.assertTrue(result["bound_valid_for_saved_coefficients"])
        self.assertGreaterEqual(gap, 0)
        self.assertGreaterEqual(rational(result["objective_gap_upper_bound"]), gap)

    def test_three_groups_nonuniform_multipliers(self):
        grams = [[[2.0, 1.0], [1.0, 3.0]], [[1.0, 0.0], [0.0, 4.0]], [[0.0, 0.0], [0.0, 0.0]]]
        cross = [[1.0, 0.5], [0.25, 1.0], [0.0, 0.0]]
        multipliers = [0.25, 0.5, 0.0]
        ridge = 0.125
        expected_a = [[sum((F(1, 3) + F.from_float(multipliers[g])) * F.from_float(grams[g][i][k]) for g in range(3)) + (F(1, 8) if i == k else 0) for k in range(2)] for i in range(2)]
        expected_b = [sum((F(1, 3) + F.from_float(multipliers[g])) * F.from_float(cross[g][i]) for g in range(3)) for i in range(2)]
        problem = build_problem(grams, cross, ridge, [0.0, 0.0], multipliers)
        self.assertEqual([[F(x, problem["DA"]) for x in row] for row in problem["A"]], expected_a)
        self.assertEqual([F(x, problem["DB"]) for x in problem["b"]], expected_b)
        lower, inverse = factor([[float(x) for x in row] for row in expected_a])
        result = verify_qcqp_bound(grams, cross, ridge, [0.0, 0.0], multipliers, lower, inverse)
        self.assertTrue(result["bound_valid_for_saved_coefficients"])


if __name__ == "__main__":
    unittest.main()
