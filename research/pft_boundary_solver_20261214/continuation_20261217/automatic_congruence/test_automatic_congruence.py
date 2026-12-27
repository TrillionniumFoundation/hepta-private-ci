import itertools
import random
import unittest

from automatic_congruence import (
    construct, quadratic, verify_congruence, native_route, native_exact_witness,
    NATIVE_TRANSFORM_BOUND,
)

Q = 1 << 24


def gram(rows):
    n = len(rows[0])
    return [[sum(r[i] * r[j] for r in rows) for j in range(n)] for i in range(n)]


def principal_minors_psd_3(matrix):
    a, b, c = matrix[0]
    _, d, e = matrix[1]
    _, _, f = matrix[2]
    return (min(a, d, f) >= 0 and a * d - b * b >= 0 and
            a * f - c * c >= 0 and d * f - e * e >= 0 and
            a * d * f + 2 * b * c * e - a * e * e - d * c * c - f * b * b >= 0)


class ExactCongruenceTests(unittest.TestCase):
    def assert_verified(self, matrix, result):
        if result["status"] == "not_psd":
            self.assertLess(quadratic(matrix, result["negative_witness"]), 0)
        else:
            self.assertTrue(result["status"].startswith("psd_"))
            self.assertEqual(verify_congruence(matrix, result["transform"]),
                             result["transformed_diagonal"])
            self.assertEqual(result["rank"], sum(x > 0 for x in result["transformed_diagonal"]))
        self.assertFalse(result["native_admission_executed"])

    def test_all_small_symmetric_matrices_against_principal_minors(self):
        # Independent algebraic criterion, including zero pivots and negative
        # eigenvalues after several positive leading minors.
        for values in itertools.product(range(-2, 3), repeat=6):
            a, b, c, d, e, f = values
            matrix = [[a, b, c], [b, d, e], [c, e, f]]
            result = construct(matrix)
            self.assertEqual(result["status"].startswith("psd_"),
                             principal_minors_psd_3(matrix), values)
            self.assert_verified(matrix, result)

    def test_existing_native_singular_fixture_constructed_without_given_C(self):
        matrix = [[4 * Q * Q, 2 * Q * Q], [2 * Q * Q, Q * Q]]
        result = construct(matrix)
        self.assertEqual(result["transform"], [[1, 0], [-1, 2]])
        self.assertEqual(result["rank"], 1)
        self.assertEqual(result["status"], "psd_transform_within_native_word_bound")
        self.assert_verified(matrix, result)

    def test_legitimate_native_row_cannot_fit_the_fixed_transform_profile(self):
        x = NATIVE_TRANSFORM_BOUND + 1
        matrix = gram([[x, Q]])
        result = construct(matrix)
        self.assertEqual(result["transform"], [[1, 0], [-Q, x]])
        self.assertEqual(result["status"], "psd_transform_outside_native_word_bound")
        self.assert_verified(matrix, result)

    def test_singular_rank_with_intermittent_zero_pivots(self):
        rows = [[0, 3, 6, 0, Q], [0, -2, -4, 0, Q]]
        result = construct(gram(rows))
        self.assertEqual(result["rank"], 2)
        self.assert_verified(gram(rows), result)

    def test_generated_grams_and_global_sum_are_exactly_psd(self):
        rng = random.Random(261217)
        for width in (2, 4, 8, 16):
            for row_count in (1, 3, 20):
                rows = [[rng.randrange(-30, 31) for _ in range(width - 1)] + [Q]
                        for _ in range(row_count)]
                matrix = gram(rows)
                result = construct(matrix)
                self.assert_verified(matrix, result)
                half = row_count // 2
                if half:
                    left, right = gram(rows[:half]), gram(rows[half:])
                    merged = [[a + b for a, b in zip(l, r)] for l, r in zip(left, right)]
                    self.assertEqual(merged, matrix)
                    self.assertEqual(construct(merged), result)

    def test_negative_witness_at_zero_and_late_negative_pivots(self):
        for matrix in ([[0, 1], [1, 100]], [[1, 2], [2, 1]],
                       [[1, 0, 0], [0, 0, -1], [0, -1, 2]]):
            result = construct(matrix)
            self.assertEqual(result["status"], "not_psd")
            self.assert_verified(matrix, result)

    def test_budget_refusal_is_not_an_indefiniteness_verdict(self):
        result = construct(gram([[Q, Q]]), maximum_bits=32)
        self.assertEqual(result["status"], "unresolved_reduced_bit_budget")
        self.assertNotIn("negative_witness", result)

    def test_tampered_transform_is_rejected_independently(self):
        matrix = [[4, 2], [2, 1]]
        result = construct(matrix)
        result["transform"][1][0] += 1
        with self.assertRaises(ValueError):
            verify_congruence(matrix, result["transform"])

    def test_existing_sdd_proof_does_not_depend_on_an_ldl_bit_budget(self):
        matrix = [[Q * Q, Q * Q], [Q * Q, Q * Q]]
        self.assertEqual(native_route(matrix, maximum_bits=32)["route"], "existing_sdd")

    def test_native_witness_uses_canonical_sign_and_little_endian_words(self):
        result = construct(gram([[NATIVE_TRANSFORM_BOUND + 1, Q]]))
        native = native_exact_witness(result)
        self.assertEqual(native["transform"][1], {"sign": "nonnegative", "words_le": []})
        self.assertEqual(native["transform"][2], {"sign": "negative", "words_le": [Q]})

    def test_invalid_wire_types_and_ranges(self):
        for matrix in ([[True]], [[1.0]], [[1, 2], [0, 1]], [], [[1 << 71]], [[1], [2]]):
            with self.assertRaises(ValueError):
                construct(matrix)


if __name__ == "__main__":
    unittest.main()
