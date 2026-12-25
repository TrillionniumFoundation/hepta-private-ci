"""Regression tests for replacing rational arithmetic by exact Bareiss steps."""

import itertools
import unittest

from automatic_congruence import construct, verify_congruence, quadratic
from bareiss_congruence import construct_bareiss


def principal_minors_psd(matrix):
    a, b, c = matrix[0]
    _, d, e = matrix[1]
    _, _, f = matrix[2]
    determinant = a * d * f + 2 * b * c * e - a * e * e - d * c * c - f * b * b
    return min(a, d, f, a * d - b * b, a * f - c * c, d * f - e * e, determinant) >= 0


def gram(rows):
    return [[sum(row[i] * row[j] for row in rows) for j in range(len(rows[0]))]
            for i in range(len(rows[0]))]


class BareissTests(unittest.TestCase):
    def compare(self, matrix):
        reference = construct(matrix)
        result = construct_bareiss(matrix)
        self.assertEqual(result["status"], reference["status"])
        if result["status"].startswith("psd_"):
            self.assertEqual(result["transform"], reference["transform"])
            self.assertEqual(result["transformed_diagonal"], reference["transformed_diagonal"])
            self.assertEqual(result["rank"], reference["rank"])
            self.assertEqual(verify_congruence(matrix, result["transform"]), result["transformed_diagonal"])
        else:
            self.assertEqual(result["status"], "not_psd")
            self.assertEqual(result["negative_witness"], reference["negative_witness"])
            self.assertEqual(result["failed_pivot"], reference["failed_pivot"])
            self.assertLess(quadratic(matrix, result["negative_witness"]), 0)
        return result

    def test_all_15625_small_symmetric_matrices(self):
        for a, b, c, d, e, f in itertools.product(range(-2, 3), repeat=6):
            matrix = [[a, b, c], [b, d, e], [c, e, f]]
            result = self.compare(matrix)
            self.assertEqual(result["status"].startswith("psd_"), principal_minors_psd(matrix))

    def test_zero_pivots_retain_last_positive_minor(self):
        matrix = gram([[0, 3, 6, 0, 11], [0, -2, -4, 0, 11]])
        result = self.compare(matrix)
        self.assertEqual(result["rank"], 2)
        self.assertEqual(result["zero_pivots_completed"], 3)

    def test_zero_cross_and_negative_pivots_after_positive(self):
        self.compare([[4, 2, 0], [2, 1, 1], [0, 1, 7]])
        self.compare([[4, 2, 0], [2, 1, 0], [0, 0, -3]])
        self.compare([[-1]])

    def test_width65_low_rank_with_skipped_columns(self):
        rows = [[0 if j % 7 == 0 else ((j + 1) * (k + 2) + j * k * k) % 17 - 8
                 for j in range(64)] + [1 << 24] for k in range(4)]
        result = self.compare(gram(rows))
        self.assertLessEqual(result["rank"], 4)
        self.assertEqual(result["width"], 65)

    def test_width65_largest_diagonal_domain(self):
        matrix = [[(1 << 70) if i == j else 0 for j in range(65)] for i in range(65)]
        result = self.compare(matrix)
        self.assertEqual(result["rank"], 65)
        self.assertLessEqual(result["maximum_construction_integer_bits"], 16384)

    def test_legitimate_rank_one_beyond_legacy_transform(self):
        q = 1 << 24
        x = (1 << 20) + 1
        result = self.compare(gram([[x, q]]))
        self.assertEqual(result["transform"], [[1, 0], [-q, x]])

    def test_budget_exhaustion_is_unresolved(self):
        result = construct_bareiss([[1 << 40]], maximum_bits=32)
        self.assertEqual(result["status"], "unresolved_integer_construction_budget")
        self.assertNotIn("transform", result)

    def test_invalid_matrix_rejected_before_elimination(self):
        for matrix in ([[1, 2], [0, 1]], [[True]], [[1 << 71]], [[1.0]]):
            with self.assertRaises(ValueError):
                construct_bareiss(matrix)


if __name__ == "__main__":
    unittest.main(verbosity=2)
