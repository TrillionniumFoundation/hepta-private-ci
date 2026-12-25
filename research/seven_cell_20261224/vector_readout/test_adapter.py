"""Qualification: python -B test_adapter.py /path/to/readout.so."""
import ctypes as ct
from fractions import Fraction
from pathlib import Path
import random
import sys
import unittest

from adapter import Q, WEIGHT_OFFSET, Readout, pack_words

IMAGE = Path(sys.argv.pop(1)) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else Path(__file__).with_name("readout.so")


def rational_oracle(weights, rows):
    """Exact rational real-valued dot products and Python rational rounding."""
    return [[round(max(Fraction(0), min(Fraction(Q), Fraction(head[-1]) +
                   sum((Fraction(a * b, Q) for a, b in zip(head[:-1], row)), Fraction(0)))))
             for head in weights] for row in rows]


def integer_oracle(weights, rows):
    result = []
    for row in rows:
        scores = []
        for head in weights:
            total = head[-1] * Q + sum(a * b for a, b in zip(head[:-1], row))
            whole, remainder = divmod(min(Q * Q, max(0, total)), Q)
            scores.append(whole + int(2 * remainder > Q or
                                      (2 * remainder == Q and whole % 2 == 1)))
        result.append(scores)
    return result


class NativeReadoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native = Readout(IMAGE)

    def assert_oracles(self, weights, rows):
        frozen = ([list(head) for head in weights], [list(row) for row in rows])
        expected = rational_oracle(weights, rows)
        self.assertEqual(integer_oracle(weights, rows), expected)
        before_calls = self.native.calls
        self.assertEqual(self.native.scores(weights, rows), expected)
        self.assertEqual(self.native.calls - before_calls, 1)
        self.assertEqual((weights, rows), frozen)

    def invoke(self, r=2, d=2, h=2, *, weights=None, inputs=None, output=None):
        weights = pack_words([WEIGHT_OFFSET + Q] * 6) if weights is None else weights
        inputs = pack_words([Q] * 4) if inputs is None else inputs
        output = b"\xa5" * 39 if output is None else output
        return self.native.call_raw(r, d, h, weights, inputs, output)

    def test_random_matrices_match_two_exact_oracles(self):
        rng = random.Random(20261225)
        for _ in range(96):
            d, h, r = rng.randint(1, 64), rng.randint(1, 16), rng.randint(0, 9)
            weights = [[rng.randint(-WEIGHT_OFFSET, WEIGHT_OFFSET) for _ in range(d + 1)]
                       for _ in range(h)]
            rows = [[rng.randint(-Q, Q) for _ in range(d)] for _ in range(r)]
            self.assert_oracles(weights, rows)

    def test_round_to_nearest_ties_even_and_clip(self):
        weights = [[w, bias] for w, bias in [(1, 0), (3, 0), (5, 0), (-3, 2),
                                             (1, Q - 1), (1, Q), (-1, 0), (8 * Q, 8 * Q)]]
        rows = [[Q // 2 - 1], [Q // 2], [Q // 2 + 1], [-Q], [Q]]
        self.assert_oracles(weights, rows)
        self.assertEqual(self.native.scores(weights[:4], [[Q // 2]]), [[0, 2, 2, 0]])

    def test_final_feature_and_final_head_affect_real_output(self):
        weights = [[0] * 63 + [Q // 2, Q // 2],
                   [0] * 63 + [-Q // 2, Q // 2]]
        rows = [[0] * 63 + [Q], [0] * 63 + [-Q]]
        self.assert_oracles(weights, rows)
        self.assertEqual(self.native.scores(weights, rows), [[Q, 0], [0, Q]])

    def test_maximum_shape_and_large_accumulators(self):
        weights = [[(1 if h % 2 == 0 else -1) * WEIGHT_OFFSET] * 65 for h in range(16)]
        rows = [[(1 if r % 2 == 0 else -1) * Q] * 64 for r in range(1024)]
        expected = [[Q if (r + h) % 2 == 0 else 0 for h in range(16)] for r in range(1024)]
        self.assertEqual(self.native.scores(weights, rows), expected)

    def test_shape_rejection_precedes_buffer_access(self):
        for shape in [(1025, 2, 2), (2, 0, 2), (2, 65, 2), (2, 2, 0), (2, 2, 17),
                      ((1 << 64) - 1, 2, 2), (2, (1 << 64) - 1, 2)]:
            with self.subTest(shape=shape):
                result = self.invoke(*shape)
                self.assertEqual((result.wrapper_status, result.core_status, result.output),
                                 (0, 1, b"\xa5" * 39))

    def test_exact_source_lengths_and_output_capacity(self):
        for length in [0, 47, 49]:
            result = self.invoke(weights=b"\0" * length)
            self.assertEqual((result.core_status, result.output), (1, b"\xa5" * 39))
        for length in [0, 31, 33]:
            result = self.invoke(inputs=b"\0" * length)
            self.assertEqual((result.core_status, result.output), (1, b"\xa5" * 39))
        for length in [0, 1, 31]:
            result = self.invoke(output=b"\xa5" * length)
            self.assertEqual((result.core_status, result.output), (2, b"\xa5" * length))

    def test_all_weights_and_inputs_validate_before_any_output(self):
        for bad in [16 * Q + 1, (1 << 64) - 1]:
            for index in [0, 4, 5]:
                weights = [WEIGHT_OFFSET + Q] * 6
                weights[index] = bad
                result = self.invoke(weights=pack_words(weights))
                self.assertEqual((result.wrapper_status, result.core_status, result.output),
                                 (0, 3, b"\xa5" * 39))
        for bad in [2 * Q + 1, (1 << 64) - 1]:
            for index in [0, 3]:
                inputs = [Q] * 4
                inputs[index] = bad
                result = self.invoke(inputs=pack_words(inputs))
                self.assertEqual((result.wrapper_status, result.core_status, result.output),
                                 (0, 4, b"\xa5" * 39))

    def test_empty_batch_still_validates_weights_and_preserves_all_output(self):
        good = self.invoke(r=0, inputs=b"", output=b"tail\x00")
        self.assertEqual((good.wrapper_status, good.core_status, good.output), (0, 0, b"tail\x00"))
        bad = self.invoke(r=0, inputs=b"", weights=pack_words([0] * 5 + [16 * Q + 1]))
        self.assertEqual((bad.core_status, bad.output), (3, b"\xa5" * 39))
        self.assert_oracles([[0, Q]], [])

    def test_success_preserves_unaligned_tail(self):
        result = self.invoke()
        self.assertEqual((result.wrapper_status, result.core_status, result.output),
                         (0, 0, pack_words([Q] * 4) + b"\xa5" * 7))

    def test_wrapper_rejects_alias_null_and_extent_without_writing(self):
        weights = ct.create_string_buffer(pack_words([WEIGHT_OFFSET, WEIGHT_OFFSET]), 16)
        inputs = ct.create_string_buffer(pack_words([Q]), 8)
        output = ct.create_string_buffer(b"\xa5" * 8, 8)
        too_large = ct.create_string_buffer((1 << 20) + 1)
        for pointer, size, destination, expected in [
                (weights, 16, weights, 4),
                (None, 16, output, 2),
                (too_large, len(too_large), output, 1)]:
            before = tuple(bytes(b) for b in (weights, inputs, output, too_large))
            status = self.native._call(1, 1, 1, pointer, size, inputs, 8, destination, 8)
            self.assertEqual((status >> 32, status & 0xffffffff), (expected, 0))
            self.assertEqual(tuple(bytes(b) for b in (weights, inputs, output, too_large)), before)

    def test_host_rejects_ragged_noninteger_or_out_of_domain_values(self):
        cases = [([], [[0]]), ([[0, 0], [0]], [[0]]), ([[0, 0]], [[0, 0]]),
                 ([[True, 0]], [[0]]), ([[0, 0]], [[0.0]]),
                 ([[WEIGHT_OFFSET + 1, 0]], [[0]]), ([[0, 0]], [[Q + 1]])]
        before = self.native.calls
        for weights, rows in cases:
            with self.assertRaises(ValueError):
                self.native.scores(weights, rows)
        self.assertEqual(self.native.calls, before)
        with self.assertRaises(ValueError):
            Readout(IMAGE, expected_sha256="0" * 64)


if __name__ == "__main__":
    unittest.main()
