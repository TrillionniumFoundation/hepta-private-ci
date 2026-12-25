import itertools
import random
import unittest

from charpoly_psd import PRIMES, analyze_psd, charpoly_plus_mod, coefficient_bound_bits


def exact_newton_coefficients(matrix):
    n = len(matrix)
    power = [[int(i == j) for j in range(n)] for i in range(n)]
    traces, elementary = [0], [1]
    for order in range(1, n + 1):
        power = [[sum(power[i][k] * matrix[k][j] for k in range(n))
                  for j in range(n)] for i in range(n)]
        traces.append(sum(power[i][i] for i in range(n)))
        numerator = sum((1 if k % 2 else -1) * elementary[order - k] * traces[k]
                        for k in range(1, order + 1))
        quotient, remainder = divmod(numerator, order)
        if remainder:
            raise ArithmeticError("Newton integer identity failed")
        elementary.append(quotient)
    return list(reversed(elementary))


def principal_minor_psd3(g):
    a, b, c = g[0]
    _, d, e = g[1]
    _, _, f = g[2]
    determinant = a * (d * f - e * e) - b * (b * f - c * e) + c * (b * e - c * d)
    return all(v >= 0 for v in (a, d, f, a * d - b * b,
                                a * f - c * c, d * f - e * e, determinant))


class CharpolyPsdTests(unittest.TestCase):
    def test_all_15625_symmetric_three_by_three_matrices(self):
        for a, b, c, d, e, f in itertools.product(range(-2, 3), repeat=6):
            g = [[a, b, c], [b, d, e], [c, e, f]]
            result = analyze_psd(g)
            self.assertEqual(result["is_psd"], principal_minor_psd3(g), g)
            self.assertEqual(result["coefficients_ascending"], exact_newton_coefficients(g), g)

    def test_hessenberg_similarity_against_exact_newton_for_nonsymmetric_matrices(self):
        rng = random.Random(663019)
        for n in range(1, 7):
            for _ in range(20):
                g = [[rng.randint(-4, 4) for _ in range(n)] for _ in range(n)]
                expected = exact_newton_coefficients(g)
                for prime in (2, 3, 5, 7, PRIMES[0]):
                    self.assertEqual(charpoly_plus_mod(g, prime), [v % prime for v in expected])

    def test_explicit_pivot_swaps_and_zero_columns(self):
        fixtures = [
            [[1, 0, 2], [0, 4, 3], [2, 3, 5]],
            [[0, 0, 0, 1], [0, 0, 2, 3], [0, 2, 4, 5], [1, 3, 5, 6]],
            [[2, 0, 0], [0, 3, 5], [0, 5, 7]],
        ]
        for g in fixtures:
            self.assertEqual(analyze_psd(g)["coefficients_ascending"], exact_newton_coefficients(g))

    def test_modular_rank_collapse_does_not_change_integer_verdict(self):
        prime = PRIMES[0]
        result = analyze_psd([[prime, prime], [prime, prime]])
        self.assertTrue(result["is_psd"])
        self.assertEqual(result["rank_if_psd"], 1)
        self.assertEqual(result["coefficients_ascending"], [0, 2 * prime, 1])
        bad = analyze_psd([[prime, 0], [0, -1]])
        self.assertFalse(bad["is_psd"])
        self.assertEqual(bad["coefficients_ascending"], [-prime, prime - 1, 1])

    def test_zero_and_word_boundary_at_width_65(self):
        zero = analyze_psd([[0] * 65 for _ in range(65)])
        self.assertEqual(zero["rank_if_psd"], 0)
        diagonal = analyze_psd([[(1 << 70) if i == j else 0 for j in range(65)] for i in range(65)])
        self.assertTrue(diagonal["is_psd"])
        self.assertEqual(diagonal["rank_if_psd"], 65)
        self.assertEqual(diagonal["coefficients_ascending"][0], 1 << (70 * 65))
        self.assertEqual(diagonal["prime_count"], 162)
        self.assertEqual(coefficient_bound_bits(65, 70), 4843)
        self.assertLessEqual(diagonal["crt_modulus_bits"], 31 * 162)

    def test_rank_and_dense_indefinite_controls(self):
        rows = [[1, 2, 3, 4], [0, 1, 0, 1]]
        gram = [[sum(row[i] * row[j] for row in rows) for j in range(4)] for i in range(4)]
        result = analyze_psd(gram)
        self.assertEqual(result["rank_if_psd"], 2)
        for g in ([[-1, 0, 0], [0, -1, 0], [0, 0, 3]],
                  [[4, -3, -3], [-3, 4, -3], [-3, -3, 4]], [[0, 1], [1, 0]]):
            self.assertFalse(analyze_psd(g)["is_psd"])

    def test_symmetry_is_required_even_for_nonnegative_polynomial(self):
        rotation = [[0, -1], [1, 0]]
        self.assertEqual(charpoly_plus_mod(rotation, PRIMES[0]), [1, 0, 1])
        with self.assertRaisesRegex(ValueError, "symmetric"):
            analyze_psd(rotation)

    def test_shape_type_and_word_bounds(self):
        for value in ([], [[1, 2]], [[0] * 66 for _ in range(66)], [[(1 << 70) + 1]]):
            with self.assertRaises(ValueError):
                analyze_psd(value)
        for word in (True, 1.0):
            with self.assertRaises(TypeError):
                analyze_psd([[word]])


if __name__ == "__main__":
    unittest.main()
