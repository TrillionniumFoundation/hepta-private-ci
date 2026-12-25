"""Finite qualification of signed affine arithmetic and the actual native ABI."""
import ctypes as ct
from fractions import Fraction
from pathlib import Path
import random
import struct
import sys
import unittest

from adapter import Q, WEIGHT_OFFSET, pack_words
from signed_adapter import SignedReadout

IMAGE = Path(sys.argv.pop(1)) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else Path(__file__).with_name("readout_signed.so")


def rational_oracle(weights, rows):
    return [[round(Fraction(head[-1]) + sum(
        (Fraction(a * b, Q) for a, b in zip(head[:-1], row)), Fraction(0)))
        for head in weights] for row in rows]


def integer_oracle(weights, rows):
    result = []
    for row in rows:
        scores = []
        for head in weights:
            total = head[-1] * Q + sum(a * b for a, b in zip(head[:-1], row))
            whole, remainder = divmod(total, Q)
            scores.append(whole + int(2 * remainder > Q or
                                      (2 * remainder == Q and whole % 2 == 1)))
        result.append(scores)
    return result


class SignedReadoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native = SignedReadout(IMAGE)

    def assert_oracles(self, weights, rows):
        before = ([list(head) for head in weights], [list(row) for row in rows])
        expected = rational_oracle(weights, rows)
        self.assertEqual(integer_oracle(weights, rows), expected)
        calls = self.native.calls
        self.assertEqual(self.native.scores(weights, rows), expected)
        self.assertEqual(self.native.calls - calls, 1)
        self.assertEqual((weights, rows), before)

    def test_signed_random_matrices_equal_two_independent_exact_oracles(self):
        rng = random.Random(5220261225)
        for _ in range(96):
            d, h, r = rng.randint(1, 64), rng.randint(1, 16), rng.randint(0, 9)
            weights = [[rng.randint(-WEIGHT_OFFSET, WEIGHT_OFFSET) for _ in range(d + 1)]
                       for _ in range(h)]
            rows = [[rng.randint(-Q, Q) for _ in range(d)] for _ in range(r)]
            self.assert_oracles(weights, rows)

    def test_both_signs_round_nearest_ties_even(self):
        weights = [[w, 0] for w in [1, 3, 5, -1, -3, -5]]
        self.assertEqual(self.native.scores(weights, [[Q // 2]]), [[0, 2, 2, 0, -2, -2]])
        self.assert_oracles(weights, [[Q // 2 - 1], [Q // 2], [Q // 2 + 1], [-Q // 2]])

    def test_negative_and_above_one_outputs_are_not_clipped(self):
        self.assertEqual(self.native.scores([[Q, -2 * Q], [3 * Q, Q]], [[Q], [-Q]]),
                         [[-Q, 4 * Q], [-3 * Q, -2 * Q]])

    def test_last_feature_last_head_and_empty_batch(self):
        weights = [[0] * 63 + [Q, -2 * Q], [0] * 63 + [-Q, 2 * Q]]
        rows = [[0] * 63 + [Q], [0] * 63 + [-Q]]
        self.assert_oracles(weights, rows)
        self.assert_oracles(weights, [])

    def test_full_shape_attains_positive_and_negative_affine_bounds(self):
        weights = [[(1 if h % 2 == 0 else -1) * WEIGHT_OFFSET] * 65 for h in range(16)]
        rows = [[(1 if r % 2 == 0 else -1) * Q] * 64 for r in range(1024)]
        expected = [[(1 if h % 2 == 0 else -1) * (520 if r % 2 == 0 else -504) * Q
                     for h in range(16)] for r in range(1024)]
        self.assertEqual(self.native.scores(weights, rows), expected)

    def test_prevalidation_rejects_shape_lengths_and_last_bad_coordinate_atomically(self):
        weights = pack_words([WEIGHT_OFFSET, WEIGHT_OFFSET - Q])
        inputs = pack_words([Q, 2 * Q])
        output = b"\xa5" * 19
        cases = [
            (1025, 1, 1, weights, inputs, output, 1),
            (2, 0, 1, weights, inputs, output, 1),
            (2, 1, 17, weights, inputs, output, 1),
            (2, 1, 1, weights[:-1], inputs, output, 1),
            (2, 1, 1, weights, inputs + b"\0", output, 1),
            (2, 1, 1, weights, inputs, output[:15], 2),
            (2, 1, 1, pack_words([WEIGHT_OFFSET, 16 * Q + 1]), inputs, output, 3),
            (2, 1, 1, weights, pack_words([Q, 2 * Q + 1]), output, 4),
            (0, 1, 1, pack_words([WEIGHT_OFFSET, 16 * Q + 1]), b"", output, 3),
        ]
        for r, d, h, w, x, y, code in cases:
            result = self.native.call_raw(r, d, h, w, x, y)
            self.assertEqual((result.wrapper_status, result.core_status, result.output), (0, code, y))
        result = self.native.call_raw(2, 1, 1, weights, inputs, output)
        self.assertEqual((result.wrapper_status, result.core_status, result.output),
                         (0, 0, struct.pack("<qq", -Q, -Q) + output[16:]))

    def test_actual_wrapper_rejects_alias_null_and_oversized_valid_allocation(self):
        weights = ct.create_string_buffer(pack_words([WEIGHT_OFFSET, WEIGHT_OFFSET]), 16)
        inputs = ct.create_string_buffer(pack_words([Q]), 8)
        output = ct.create_string_buffer(b"\xa5" * 8, 8)
        too_large = ct.create_string_buffer((1 << 20) + 1)
        for pointer, size, destination, expected in [
                (weights, 16, weights, 4), (None, 16, output, 2),
                (too_large, len(too_large), output, 1)]:
            before = tuple(bytes(b) for b in (weights, inputs, output, too_large))
            status = self.native._call(1, 1, 1, pointer, size, inputs, 8, destination, 8)
            self.assertEqual((status >> 32, status & 0xffffffff), (expected, 0))
            self.assertEqual(tuple(bytes(b) for b in (weights, inputs, output, too_large)), before)

    def test_host_domain_validation_and_image_identity(self):
        before = self.native.calls
        for weights, rows in [([], [[0]]), ([[0, 0]], [[Q + 1]]),
                              ([[WEIGHT_OFFSET + 1, 0]], [[0]]),
                              ([[True, 0]], [[0]]), ([[0, 0]], [[0.0]]),
                              ([[0, 0]], [[0, 0]])]:
            with self.assertRaises(ValueError):
                self.native.scores(weights, rows)
        self.assertEqual(self.native.calls, before)
        with self.assertRaises(ValueError):
            SignedReadout(IMAGE, expected_sha256="0" * 64)


if __name__ == "__main__":
    unittest.main()
