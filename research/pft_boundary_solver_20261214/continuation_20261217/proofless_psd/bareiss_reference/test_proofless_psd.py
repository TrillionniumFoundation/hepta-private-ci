"""Independent all-principal-minor and profile-bound tests."""
from itertools import product, permutations
import unittest
from proofless_psd import verify_psd_fraction_free, MAX_ENTRY

EXHAUSTIVE_SUMMARY = {}


def determinant(matrix):
    n = len(matrix)
    total = 0
    for perm in permutations(range(n)):
        inversions = sum(perm[i] > perm[j] for i in range(n) for j in range(i+1, n))
        term = -1 if inversions % 2 else 1
        for i in range(n):
            term *= matrix[i][perm[i]]
        total += term
    return total


def principal_matrix(matrix, indices):
    return [[matrix[i][j] for j in indices] for i in indices]


class ProoflessTests(unittest.TestCase):
    def test_all_15625_symmetric_integer_3_by_3(self):
        statuses = {"psd": 0, "not_psd": 0}
        for a, b, c, d, e, f in product(range(-2, 3), repeat=6):
            g = [[a, b, c], [b, d, e], [c, e, f]]
            minors = [(1, a), (1, d), (1, f),
                      (2, a*d-b*b), (2, a*f-c*c), (2, d*f-e*e),
                      (3, a*d*f+2*b*c*e-a*e*e-d*c*c-f*b*b)]
            expected = all(value >= 0 for _, value in minors)
            result = verify_psd_fraction_free(g)
            self.assertEqual(result["status"], "psd" if expected else "not_psd", g)
            statuses[result["status"]] += 1
            if expected:
                rank = max((order for order, value in minors if value != 0), default=0)
                self.assertEqual(result["rank"], rank, g)
            else:
                indices = result["negative_principal_indices"]
                actual = determinant(principal_matrix(g, indices))
                self.assertLess(actual, 0, g)
                self.assertEqual(actual, int(result["negative_principal_minor_decimal"]), g)
        self.assertEqual(sum(statuses.values()), 15625)
        EXHAUSTIVE_SUMMARY.update(statuses)

    def test_skip_zero_preserves_previous_positive_determinant(self):
        g = [[2, 0, 1, 1], [0, 0, 0, 0],
             [1, 0, 3, 1], [1, 0, 1, 4]]
        result = verify_psd_fraction_free(g)
        self.assertEqual(result["status"], "psd")
        self.assertEqual(result["rank"], 3)
        self.assertEqual(result["positive_pivot_indices"], [0, 2, 3])
        self.assertEqual(result["zero_pivot_indices"], [1])
        self.assertEqual(result["counters"]["nontrivial_exact_divisions"], 1)
        self.assertEqual(result["counters"]["maximum_stored_bits"], 5)  # final minor 17
        g[-1][-1] = 0
        result = verify_psd_fraction_free(g)
        self.assertEqual(result["negative_principal_indices"], [0, 2, 3])
        self.assertEqual(result["negative_principal_minor_decimal"], "-3")

    def test_zero_pivot_nonzero_cross_minor(self):
        result = verify_psd_fraction_free([[2, 2, 0], [2, 2, 2], [0, 2, 9]])
        self.assertEqual(result["reason"], "zero_pivot_with_nonzero_cross")
        self.assertEqual(result["negative_principal_minor_decimal"], "-8")
        self.assertEqual(result["negative_principal_indices"], [0, 1, 2])

    def test_maximum_profile_dimension_and_magnitude(self):
        g = [[MAX_ENTRY if i == j else 0 for j in range(65)] for i in range(65)]
        result = verify_psd_fraction_free(g)
        self.assertEqual(result["status"], "psd")
        self.assertEqual(result["rank"], 65)
        self.assertEqual(result["counters"]["schur_updates"], 45760)
        self.assertEqual(result["counters"]["maximum_stored_bits"], 4551)
        self.assertEqual(result["counters"]["maximum_product_bits"], 8961)
        self.assertLessEqual(result["counters"]["maximum_numerator_bits"], 9493)
        self.assertEqual(result["external_psd_certificate_bytes"], 0)

    def test_singular_width_65(self):
        rows = [[0] + [((j+1)*(k+2)+j*j) % 13 - 6 for j in range(63)] + [1]
                for k in range(5)]
        g = [[sum(row[i]*row[j] for row in rows) for j in range(65)] for i in range(65)]
        result = verify_psd_fraction_free(g)
        self.assertEqual(result["status"], "psd")
        self.assertLessEqual(result["rank"], 5)
        self.assertIn(0, result["zero_pivot_indices"])

    def test_budget_refusal_is_not_non_psd(self):
        a = verify_psd_fraction_free([[MAX_ENTRY]], stored_limit_bits=70)
        self.assertEqual(a["status"], "unresolved_bit_budget")
        b = verify_psd_fraction_free([[2, 1], [1, 2]], scratch_limit_bits=2)
        self.assertEqual(b["status"], "unresolved_bit_budget")
        self.assertEqual(b["counters"]["maximum_product_bits"], 3)

    def test_zero_and_negative_singletons(self):
        self.assertEqual(verify_psd_fraction_free([[0]])["rank"], 0)
        self.assertEqual(verify_psd_fraction_free([[-MAX_ENTRY]])["status"], "not_psd")

    def test_hadamard_integer_bound(self):
        self.assertLess(65**65, 1 << 392)
        self.assertEqual(65*64*66//6, 45760)
        self.assertGreaterEqual(150*32, 4746)
        self.assertGreaterEqual(300*32, 9493)

    def test_invalid_profile_inputs(self):
        for matrix in [[], [[1, 0]], [[True]], [[1.0]], [[MAX_ENTRY+1]],
                       [[1, 1], [0, 1]], [[0]*66 for _ in range(66)]]:
            with self.assertRaises(ValueError):
                verify_psd_fraction_free(matrix)


if __name__ == "__main__":
    unittest.main(verbosity=2)
