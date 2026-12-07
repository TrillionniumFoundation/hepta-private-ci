"""Exact rank certificates remain distinct from numerical effective rank."""
import unittest
import numpy as np
from audit_frozen_matrix_gate import PRIMES, modular_rank, spectrum


class MatrixGateTests(unittest.TestCase):
    def test_full_rank_dyadic_matrix_with_tiny_singular_values(self):
        rng = np.random.default_rng(861001)
        for width in (3, 5, 8):
            rows = np.vstack((np.eye(width), rng.integers(-4, 5, size=(20, width))))
            matrix = (rows * np.exp2(np.linspace(0, -60, width).astype(int))).astype(np.float32)
            numerical = spectrum(matrix.astype(np.float64))
            self.assertLess(numerical['effective_ranks']['dimension_scaled_fp32'], width)
            for prime in PRIMES:
                cert = modular_rank(matrix, prime)
                self.assertEqual(cert['rank_lower_bound'], width)
                selected = matrix[cert['independent_row_indices']]
                self.assertEqual(modular_rank(selected, prime)['rank_lower_bound'], width)

    def test_exact_dependent_columns_do_not_get_full_rank_certificate(self):
        rng = np.random.default_rng(861003)
        matrix = np.vstack((np.eye(6), rng.integers(-5, 6, size=(20, 6)))).astype(np.float32)
        matrix[:, -1] = matrix[:, 0] + 2 * matrix[:, 1]
        for prime in PRIMES:
            self.assertEqual(modular_rank(matrix, prime)['rank_lower_bound'], 5)


if __name__ == '__main__':
    unittest.main(verbosity=2)
