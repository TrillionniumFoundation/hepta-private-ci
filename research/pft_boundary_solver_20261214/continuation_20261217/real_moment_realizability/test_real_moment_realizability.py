"""Independent exact checks for the real-row moment diagnostic."""
from fractions import Fraction
import json
import unittest

from real_moment_realizability import diagnose_real_moments


def moments(rows, targets):
    d, q = len(rows[0]), len(targets[0])
    gram = [[sum(row[i] * row[j] for row in rows)
             for j in range(d)] for i in range(d)]
    rhs = [[sum(targets[k][a] * rows[k][j] for k in range(len(rows)))
            for j in range(d)] for a in range(q)]
    return gram, rhs


class RealMomentTests(unittest.TestCase):
    def test_one_row_constructed(self):
        g, b = moments([[3, 8]], [[5, -2]])
        report = diagnose_real_moments(g, b, 1, 8)
        self.assertTrue(report["is_realizable_over_reals"])
        self.assertEqual(report["rank"], 1)
        self.assertEqual(len(report["zero_diagonal_indices"]), 1)
        json.dumps(report)

    def test_rank_exceeds_count(self):
        report = diagnose_real_moments([[64, 0], [0, 64]], [[0, 0]], 1, 8)
        self.assertTrue(report["psd"])
        self.assertEqual(report["rank"], 2)
        self.assertEqual(report["failures"], ["rank_exceeds_sample_count"])

    def test_rhs_zero_space_violation(self):
        g, b = [[0, 0], [0, 64]], [[1, 0]]
        report = diagnose_real_moments(g, b, 1, 8)
        self.assertEqual(report["failures"], ["rhs_kernel_incompatible"])
        violation = report["rhs_nullspace_violations"][0]
        v = list(map(Fraction, violation["null_vector_fraction_strings"]))
        self.assertTrue(all(sum(g[i][j] * v[j] for j in range(2)) == 0
                            for i in range(2)))
        self.assertEqual(sum(b[0][j] * v[j] for j in range(2)), 1)

    def test_negative_pivot_original_witness(self):
        g = [[-1, 0], [0, 64]]
        report = diagnose_real_moments(g, [[0, 0]], 1, 8)
        self.assertFalse(report["psd"])
        v = list(map(Fraction, report["negative_witness_fraction_strings"]))
        actual = sum(v[i] * g[i][j] * v[j] for i in range(2) for j in range(2))
        self.assertLess(actual, 0)
        self.assertEqual(actual, Fraction(report["negative_quadratic_fraction"]))

    def test_zero_pivot_cross_original_witness(self):
        g = [[1, 1, 0], [1, 1, 1], [0, 1, 64]]
        report = diagnose_real_moments(g, [[0, 0, 0]], 1, 8)
        self.assertFalse(report["psd"])
        v = list(map(Fraction, report["negative_witness_fraction_strings"]))
        actual = sum(v[i] * g[i][j] * v[j] for i in range(3) for j in range(3))
        self.assertEqual(actual, -66)
        self.assertEqual(actual, Fraction(report["negative_quadratic_fraction"]))

    def test_bias_mismatch(self):
        report = diagnose_real_moments([[1, 0], [0, 64]], [[0, 0]], 2, 8)
        self.assertFalse(report["bias_moment_matches"])
        self.assertEqual(report["failures"], ["bias_moment_mismatch"])

    def test_bias_only_rational_rhs(self):
        report = diagnose_real_moments([[12]], [[Fraction(1, 3)], [7]], 3, 2)
        self.assertTrue(report["is_realizable_over_reals"])
        self.assertEqual(report["rank"], 1)

    def test_no_targets(self):
        report = diagnose_real_moments([[1, 0], [0, 128]], [], 2, 8)
        self.assertTrue(report["is_realizable_over_reals"])
        self.assertEqual(report["target_count"], 0)

    def test_not_an_integer_realizability_verdict(self):
        for g, b in (
            ([[1, 0], [0, 128]], [[0, 0]]),
            ([[2, 0], [0, 128]], [[1, 0]]),
        ):
            report = diagnose_real_moments(g, b, 2, 8)
            self.assertTrue(report["is_realizable_over_reals"])
            self.assertEqual(report["scope"], "real_unbounded_rows_only")
        # Exhaust small integer possibilities directly for the stated examples.
        self.assertFalse(any(a + b == 0 and a*a + b*b == 1
                             for a in range(-2, 3) for b in range(-2, 3)))
        self.assertFalse(any(a + b == 0 and a - b == 1
                             for a in range(-2, 3) for b in range(-2, 3)))

    def test_existing_integer_congruence(self):
        report = diagnose_real_moments(
            [[9, 24], [24, 64]], [[15, 40]], 1, 8,
            congruence=[[1, 0], [-8, 3]], diagonal=[9, 0])
        self.assertTrue(report["is_realizable_over_reals"])
        report_bad = diagnose_real_moments(
            [[9, 24], [24, 64]], [[15, 41]], 1, 8,
            congruence=[[1, 0], [-8, 3]], diagonal=[9, 0])
        self.assertEqual(report_bad["rhs_nullspace_violations"][0]
                         ["rhs_dot_null_vector_fraction"], "3")

    def test_invalid_certificate_is_not_non_psd_claim(self):
        with self.assertRaises(ValueError):
            diagnose_real_moments(
                [[9, 24], [24, 64]], [[15, 40]], 1, 8,
                congruence=[[1, 0], [-8, 3]], diagonal=[10, 0])
        with self.assertRaises(ValueError):
            diagnose_real_moments(
                [[9, 24], [24, 64]], [[15, 40]], 1, 8,
                congruence=[[1, 0], [-8, 0]], diagonal=[9, 0])

    def test_small_explicit_rows(self):
        cases = 0
        for x in range(-2, 3):
            for y in range(-2, 3):
                g, b = moments([[x, 3]], [[y, 1 - 2*y]])
                self.assertTrue(diagnose_real_moments(g, b, 1, 3)
                                ["is_realizable_over_reals"])
                cases += 1
        for x1 in range(-2, 3):
            for x2 in range(-2, 3):
                for y1 in range(-1, 2):
                    for y2 in range(-1, 2):
                        rows = [[x1, 2*x1+1, 3], [x2, 2*x2+1, 3]]
                        targets = [[y1, -2*y1+1], [y2, -2*y2+1]]
                        g, b = moments(rows, targets)
                        report = diagnose_real_moments(g, b, 2, 3)
                        self.assertTrue(report["is_realizable_over_reals"])
                        self.assertLessEqual(report["rank"], 2)
                        cases += 1
        self.assertEqual(cases, 250)

    def test_maximum_native_augmented_dimension(self):
        q = 1 << 24
        rows = [[((j + 1) * (k + 2) + (j % 3) * k * k) % 17 - 8
                 for j in range(64)] + [q] for k in range(3)]
        g, b = moments(rows, [[3, -2], [5, 4], [-1, 0]])
        report = diagnose_real_moments(g, b, 3, q)
        self.assertTrue(report["is_realizable_over_reals"])
        self.assertEqual(report["dimension"], 65)
        self.assertLessEqual(report["rank"], 3)
        full_rank = [[int(i == j) for j in range(65)] for i in range(65)]
        full_rank[-1][-1] = q*q
        report = diagnose_real_moments(full_rank, [[0]*65], 1, q)
        self.assertEqual(report["rank"], 65)
        self.assertEqual(report["failures"], ["rank_exceeds_sample_count"])


    def test_input_validation(self):
        with self.assertRaises(TypeError):
            diagnose_real_moments([[1.0]], [[0]], 1, 1)
        with self.assertRaises(TypeError):
            diagnose_real_moments([[1]], [[0]], True, 1)
        with self.assertRaises(ValueError):
            diagnose_real_moments([[1]], [[0]], 0, 1)
        with self.assertRaises(ValueError):
            diagnose_real_moments([[1]], [[0]], 1, 0)
        with self.assertRaises(ValueError):
            diagnose_real_moments([[1, 2], [0, 1]], [[0, 0]], 1, 1)
        with self.assertRaises(ValueError):
            diagnose_real_moments([[1]], [[0]], 1, 1, diagonal=[1])


if __name__ == "__main__":
    unittest.main(verbosity=2)

