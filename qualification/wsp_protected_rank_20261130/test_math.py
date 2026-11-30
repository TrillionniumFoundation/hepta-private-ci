import struct
import unittest
import numpy as np
from rank_witness import PRIME, determinant, witness, word_residue
from protected_fisher import protected_direction


def raw(values):
    return struct.pack("<" + "d" * len(values), *values)


class ExactWitnessControls(unittest.TestCase):
    def test_binary_words_against_independent_integer_ratio(self):
        words = [0, 1, 1 << 63, (1 << 52)-1, 1 << 52, 0x7fefffffffffffff,
                 0xffefffffffffffff, 0x3ff0000000000000]
        state = 0x7240831562acb047
        for _ in range(512):
            state ^= state << 13; state &= (1 << 64)-1
            state ^= state >> 7
            state ^= state << 17; state &= (1 << 64)-1
            if (state >> 52) & 2047 != 2047:
                words.append(state)
        for word in words:
            value = struct.unpack("<d", struct.pack("<Q", word))[0]
            numerator, denominator = value.as_integer_ratio()
            expected = numerator % PRIME * pow(denominator, -1, PRIME) % PRIME
            self.assertEqual(word_residue(word), expected)

    def test_square_row_swaps_and_full_rank_witness(self):
        rows = [raw([0., 1.]), raw([1., 0.])]
        self.assertEqual(determinant(rows, 2), PRIME-1)
        got = witness(enumerate(rows), width=2)
        self.assertEqual((got["status"], got["scanned_rows"], got["determinant_mod_prime"]),
                         ("FULL_COLUMN_RANK_CERTIFIED", 2, PRIME-1))

    def test_dependent_prefix_scan_bound_and_no_read_after_certificate(self):
        def stream():
            yield 0, raw([1., 1.])
            yield 1, raw([2., 2.])
            yield 2, raw([0., 1.])
            raise AssertionError("must stop once a witness is complete")
        result = witness(stream(), width=2, max_rows=3)
        self.assertEqual([x["identity"] for x in result["witness_rows"]], [0, 2])
        limited = witness(stream(), width=2, max_rows=2)
        self.assertEqual((limited["status"], limited["modular_rank_lower_bound"]), ("INCONCLUSIVE", 1))

    def test_modular_failure_is_not_a_real_rank_deficiency(self):
        result = witness([(0, raw([float(PRIME)]))], width=1)
        self.assertEqual((result["status"], result["modular_rank_lower_bound"]), ("INCONCLUSIVE", 0))
        self.assertNotEqual(float(PRIME), 0.)

    def test_nonfinite_and_hard_shape_bounds(self):
        for word in (0x7ff0000000000000, 0xfff0000000000000, 0x7ff8000000000001):
            with self.assertRaises(ValueError):
                word_residue(word)
        for kwargs in (dict(width=50), dict(max_rows=2049), dict(width=True)):
            with self.assertRaises(ValueError):
                witness([], **kwargs)
        with self.assertRaises(ValueError):
            witness([(0, b"\0")], width=2)

    def test_exact_rank_does_not_imply_rounded_output_uniqueness(self):
        rows = [raw([.25, 1.]), raw([.125, 1.])]
        self.assertTrue(witness(enumerate(rows), width=2)["exact_dyadic_full_column_rank"])
        smallest = struct.unpack("<d", struct.pack("<Q", 1))[0]
        self.assertGreater(smallest, 0.)
        self.assertEqual([.25*smallest + 0., .125*smallest + 0.], [0., 0.])
        # The exact rational changes are nonzero despite the rounded plateau.
        self.assertGreater(smallest.as_integer_ratio()[0], 0)


class ProtectedFisherControls(unittest.TestCase):
    def test_kkt_solution_matches_independent_nullspace_parameterization(self):
        a = np.array([[4., 1., 0.], [1., 3., 1.], [0., 1., 2.]])
        v = np.array([2., -1., 4.])
        keep = np.array([[1.], [2.], [-1.]])
        direction = protected_direction(a, v, keep)
        _, _, vh = np.linalg.svd(keep.T, full_matrices=True)
        null = vh[1:].T
        independent = null @ np.linalg.solve(null.T @ a @ null, null.T @ v)
        np.testing.assert_allclose(direction, independent, rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose(keep.T @ direction, 0., atol=1e-12)
        np.testing.assert_allclose(null.T @ (a @ direction-v), 0., atol=1e-12)

    def test_full_protection_zero_and_invalid_problems_reject(self):
        np.testing.assert_allclose(protected_direction(np.eye(3), np.ones(3), np.eye(3)), 0., atol=1e-14)
        with self.assertRaises(np.linalg.LinAlgError):
            protected_direction(np.eye(2), np.ones(2), np.ones((2, 2)))
        with self.assertRaises(np.linalg.LinAlgError):
            protected_direction(np.diag([1., -1.]), np.ones(2), np.empty((2, 0)))
        with self.assertRaises(ValueError):
            protected_direction(np.array([[1., 1.], [0., 1.]]), np.ones(2), np.empty((2, 0)))

    def test_matrix_contrast_is_not_silently_another_api(self):
        with self.assertRaisesRegex(ValueError, "one contrast"):
            protected_direction(np.eye(2), np.ones((2, 1)), np.empty((2, 0)))

    def test_finite_spd_inputs_can_overflow_and_must_reject(self):
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            with self.assertRaises(ArithmeticError):
                protected_direction(np.array([[float.fromhex("0x0.0000000000001p-1022")]]),
                                    np.ones(1), np.empty((1, 0)))

    def test_centroid_protection_does_not_preserve_individual_policy_actions(self):
        states = np.array([[1., 1.], [1., -1.]])
        direction = protected_direction(np.eye(2), np.array([0., 1.]), states.mean(0)[:, None])
        np.testing.assert_array_equal(states.mean(0) @ direction, 0.)
        np.testing.assert_array_equal(states @ direction, [1., -1.])
        self.assertEqual(int(np.argmax([.2, 0.])), 0)
        self.assertEqual(int(np.argmax([.2, float(states[0] @ direction)])), 1)


if __name__ == "__main__":
    unittest.main()
