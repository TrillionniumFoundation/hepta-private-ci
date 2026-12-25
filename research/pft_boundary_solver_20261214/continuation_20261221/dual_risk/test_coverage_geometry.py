"""Independent exact-arithmetic checks of the stored-F32 rank certificates."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import unittest

import numpy as np

from coverage_geometry import PRIME, rank_lower_bound_f32


def rational_rank(matrix):
    rows = [[Fraction(float(value)) for value in row] for row in matrix]
    m, n, rank = len(rows), matrix.shape[1], 0
    for column in range(n):
        pivot = next((row for row in range(rank, m) if rows[row][column]), None)
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        divisor = rows[rank][column]
        rows[rank] = [value / divisor for value in rows[rank]]
        for row in range(rank + 1, m):
            factor = rows[row][column]
            rows[row] = [a - factor*b for a, b in zip(rows[row], rows[rank])]
        rank += 1
        if rank == m:
            break
    return rank


class CoverageGeometryTests(unittest.TestCase):
    def test_integer_minor(self):
        matrix = np.array([[1, 2], [3, 4]], dtype=np.float32)
        result = rank_lower_bound_f32(matrix)
        self.assertEqual(result["exact_real_rank_if_saturated"], rational_rank(matrix))
        self.assertEqual(result["minor_determinant_mod_prime"], PRIME - 2)
        self.assertEqual(result["common_denominator_exponent"], 0)

    def test_dyadic_scaling(self):
        matrix = np.array([[0.5, 0.25], [0.125, 0.75]], dtype=np.float32)
        result = rank_lower_bound_f32(matrix)
        self.assertEqual(result["exact_real_rank_if_saturated"], rational_rank(matrix))
        self.assertEqual(result["common_denominator_exponent"], 3)
        self.assertEqual(result["minor_determinant_mod_prime"], 22)
        determinant = Fraction(float(matrix[0, 0])) * Fraction(float(matrix[1, 1]))
        determinant -= Fraction(float(matrix[0, 1])) * Fraction(float(matrix[1, 0]))
        self.assertEqual(determinant, Fraction(11, 32))

    def test_modular_deficiency_is_not_real_deficiency(self):
        matrix = np.array([[PRIME]], dtype=np.float32)
        result = rank_lower_bound_f32(matrix)
        self.assertEqual(result["real_rank_lower_bound"], 0)
        self.assertIsNone(result["exact_real_rank_if_saturated"])
        self.assertEqual(rational_rank(matrix), 1)
        self.assertTrue(result["modular_deficiency_is_not_real_rank_upper_bound"])

    def test_subnormal_and_row_swap(self):
        tiny = np.nextafter(np.float32(0), np.float32(1))
        matrix = np.array([[0, 1], [tiny, 0]], dtype=np.float32)
        result = rank_lower_bound_f32(matrix, ["first", "second"])
        self.assertEqual(result["common_denominator_exponent"], 149)
        self.assertEqual(result["exact_real_rank_if_saturated"], rational_rank(matrix))
        self.assertEqual(result["pivot_rows"], [1, 0])
        self.assertEqual(result["pivot_row_labels"], ["second", "first"])
        # The recorded minor uses pivot row order, hence has positive determinant.
        self.assertEqual(result["minor_determinant_mod_prime"], pow(2, 149, PRIME))

    def test_rectangular_oracles(self):
        matrices = [np.array([[1, 2, 3], [2, 4, 6]], dtype=np.float32),
                    np.array([[1, 0], [0, 1], [1, 1]], dtype=np.float32),
                    np.array([[0, 0], [0, 0]], dtype=np.float32),
                    np.empty((0, 3), dtype=np.float32)]
        for matrix in matrices:
            with self.subTest(shape=matrix.shape, entries=matrix.tolist()):
                result = rank_lower_bound_f32(matrix)
                exact = rational_rank(matrix)
                self.assertLessEqual(result["real_rank_lower_bound"], exact)
                if result["exact_real_rank_if_saturated"] is not None:
                    self.assertEqual(result["exact_real_rank_if_saturated"], exact)
                self.assertNotEqual(result["minor_determinant_mod_prime"], 0)

    def test_rejects_unstated_rounding_and_nonfinite(self):
        for value in (np.eye(2), np.eye(2, dtype=complex), np.ones(3, dtype=np.float32),
                      np.array([[np.nan]], dtype=np.float32),
                      np.array([[np.inf]], dtype=np.float32)):
            with self.assertRaises(ValueError):
                rank_lower_bound_f32(value)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(CoverageGeometryTests)
    run = unittest.TextTestRunner(verbosity=2).run(suite)
    base = Path(__file__).resolve().parent
    receipt = {"tests_run": run.testsRun, "failures": len(run.failures),
               "errors": len(run.errors), "successful": run.wasSuccessful(),
               "source_sha256": hashlib.sha256((base / "coverage_geometry.py").read_bytes()).hexdigest(),
               "test_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "independent_oracle": "Python Fraction rational elimination and explicit minor determinants",
               "fresh64_read": False, "new_candidates": 0}
    (base / "COVERAGE_TEST_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    raise SystemExit(0 if run.wasSuccessful() else 1)
