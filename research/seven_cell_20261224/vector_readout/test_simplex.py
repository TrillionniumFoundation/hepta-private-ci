"""Native simplex qualification with two independent exact arithmetic oracles."""
import ctypes as ct
from fractions import Fraction
from pathlib import Path
import random
import sys
import unittest

from adapter import Q, WEIGHT_OFFSET, pack_words
from simplex_adapter import SimplexReadout

IMAGE = Path(sys.argv.pop(1)) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else Path(__file__).with_name("readout_simplex.so")


def integer_oracle(weights, rows):
    result = []
    for row in rows:
        raw = [head[-1] * Q + sum(a * b for a, b in zip(head[:-1], row, strict=True)) for head in weights]
        floor = [a // Q for a in raw]
        order = sorted(range(len(weights)), key=lambda j: (-(raw[j] % Q), j))
        for j in order[:Q - sum(floor)]:
            floor[j] += 1
        result.append(floor)
    return result


def rational_oracle(weights, rows):
    result = []
    for row in rows:
        scores = [Fraction(head[-1]) + sum((Fraction(a, Q) * b for a, b in zip(head[:-1], row, strict=True)), Fraction()) for head in weights]
        floors = [v.numerator // v.denominator for v in scores]
        fractions = [v - f for v, f in zip(scores, floors, strict=True)]
        missing = Q - sum(floors)
        for j in range(len(weights)):
            rank = sum(f > fractions[j] or (f == fractions[j] and i < j) for i, f in enumerate(fractions))
            if rank < missing:
                floors[j] += 1
        result.append(floors)
    return result


def valid_random_model(rng, features, heads):
    coefficients = [[0] * features for _ in range(heads)]
    if heads > 1:
        bound = max(1, Q // (8 * features * heads))
        for k in range(features):
            for _ in range(heads):
                first, second = rng.sample(range(heads), 2)
                amount = rng.randint(0, bound)
                coefficients[first][k] += amount
                coefficients[second][k] -= amount
    biases = [sum(abs(v) for v in row) for row in coefficients]
    remaining = Q - sum(biases)
    assert remaining >= 0
    cuts = sorted([0, remaining] + [rng.randint(0, remaining) for _ in range(heads - 1)])
    return [row + [bias + cuts[j + 1] - cuts[j]] for j, (row, bias) in enumerate(zip(coefficients, biases, strict=True))]


def encoded_weights(weights):
    return pack_words([v + WEIGHT_OFFSET for head in weights for v in head])


class SimplexReadoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native = SimplexReadout(IMAGE)

    def assert_exact(self, weights, rows):
        before = ([head[:] for head in weights], [row[:] for row in rows])
        integer = integer_oracle(weights, rows)
        self.assertEqual(rational_oracle(weights, rows), integer)
        calls = self.native.calls
        actual = self.native.scores(weights, rows)
        self.assertEqual(actual, integer)
        self.assertEqual(self.native.calls - calls, 1)
        self.assertEqual((weights, rows), before)
        h = len(weights)
        for row, answer in zip(rows, actual, strict=True):
            raw = [head[-1] * Q + sum(a * b for a, b in zip(head[:-1], row, strict=True)) for head in weights]
            missing = Q - sum(a // Q for a in raw)
            errors = [abs(y * Q - a) for y, a in zip(answer, raw, strict=True)]
            self.assertEqual(sum(answer), Q)
            self.assertGreaterEqual(min(answer), 0)
            self.assertLessEqual(max(answer), Q)
            self.assertLess(max(errors), Q)
            self.assertLessEqual(max(errors) * h, (h - 1) * Q)
            self.assertLessEqual(sum(errors) * h, 2 * missing * (h - missing) * Q)
        return actual

    def test_random_models_match_two_exact_oracles_and_joint_error_bounds(self):
        rng = random.Random(7320261225)
        for _ in range(96):
            d, h, r = rng.randint(1, 64), rng.randint(1, 16), rng.randint(0, 9)
            weights = valid_random_model(rng, d, h)
            rows = [[rng.randint(-Q, Q) for _ in range(d)] for _ in range(r)]
            self.assert_exact(weights, rows)

    def test_joint_rounding_attains_sharp_l1_bound_with_stable_ties(self):
        weights = [[1 if j < 8 else -1, Q // 16] for j in range(16)]
        answer = self.assert_exact(weights, [[Q // 2]])[0]
        self.assertEqual(answer, [Q // 16 + 1] * 8 + [Q // 16 - 1] * 8)
        raw = [Q * Q // 16 + (Q // 2 if j < 8 else -Q // 2) for j in range(16)]
        self.assertEqual(sum(abs(y * Q - a) for y, a in zip(answer, raw)), 8 * Q)

    def test_joint_rounding_attains_sharp_linf_bound(self):
        weights = [[-1, 1] for _ in range(15)] + [[15, Q - 15]]
        answer = self.assert_exact(weights, [[15 * Q // 16]])[0]
        self.assertEqual(answer, [1] + [0] * 14 + [Q - 1])
        self.assertEqual(abs(answer[0] * Q - Q // 16), 15 * Q // 16)

    def test_independent_nearest_outputs_lose_probability_mass(self):
        weights = [[1, 1], [1, 1], [-2, Q - 2]]
        row = [2 * Q // 5]
        raw = [w[-1] * Q + w[0] * row[0] for w in weights]
        independent = [round(Fraction(a, Q)) for a in raw]
        self.assertEqual(sum(independent), Q - 1)
        self.assertEqual(sum(self.assert_exact(weights, [row])[0]), Q)

    def test_empty_batch_one_head_box_corners_and_last_feature(self):
        self.assert_exact([[0, Q]], [])
        self.assertEqual(self.assert_exact([[0, Q]], [[-Q], [0], [Q]]), [[Q], [Q], [Q]])
        weights = [[0] * 63 + [Q // 2, Q // 2], [0] * 63 + [-Q // 2, Q // 2]]
        rows = [[0] * 63 + [v] for v in [-Q, -Q + 1, 0, Q - 1, Q]]
        self.assert_exact(weights, rows)

    def test_full_1024_by_64_by_16_shape_preserves_exact_probability_mass(self):
        weights = [[(1 if j < 8 else -1)] * 64 + [Q // 16] for j in range(16)]
        rows = [[(r * 131071 + k * 524287) % (2 * Q + 1) - Q for k in range(64)] for r in range(1024)]
        actual = self.native.scores(weights, rows)
        self.assertEqual(actual, integer_oracle(weights, rows))
        self.assertEqual(len(actual), 1024)
        self.assertTrue(all(sum(row) == Q and min(row) >= 0 for row in actual))

    def test_each_global_model_constraint_is_checked_before_any_output_write(self):
        output = b"\xa5" * 39
        inputs = pack_words([Q, Q, 2 * Q, 0])
        models = [
            [[Q // 8, -Q // 8, Q // 2], [-Q // 8, Q // 8, Q // 2 + 1]],
            [[Q // 8 + 1, -Q // 8, Q // 2], [-Q // 8, Q // 8, Q // 2]],
            [[1, 0, 0], [-1, 0, Q]],
        ]
        for model in models:
            result = self.native.call_raw(2, 2, 2, encoded_weights(model), inputs, output)
            self.assertEqual((result.wrapper_status, result.core_status, result.output), (0, 5, output))
            result = self.native.call_raw(0, 2, 2, encoded_weights(model), b"", output)
            self.assertEqual((result.wrapper_status, result.core_status, result.output), (0, 5, output))

    def test_shape_range_capacity_priority_and_success_tail(self):
        weights = encoded_weights([[0, Q]])
        inputs = pack_words([Q, 2 * Q])
        output = b"\xa5" * 19
        cases = [
            (1025, 1, 1, weights, inputs, output, 1),
            (2, 0, 1, weights, inputs, output, 1),
            (2, 1, 0, weights, inputs, output, 1),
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
                         (0, 0, pack_words([Q, Q]) + output[16:]))

    def test_last_input_of_full_batch_is_rejected_atomically(self):
        weights = [[0] * 64 + [Q // 16] for _ in range(16)]
        inputs = pack_words([Q] * (1024 * 64 - 1) + [2 * Q + 1])
        output = b"\xa5" * (1024 * 16 * 8 + 5)
        result = self.native.call_raw(1024, 64, 16, encoded_weights(weights), inputs, output)
        self.assertEqual((result.wrapper_status, result.core_status, result.output), (0, 4, output))

    def test_actual_wrapper_rejects_alias_null_and_oversized_valid_allocations(self):
        weights = ct.create_string_buffer(encoded_weights([[0, Q]]), 16)
        inputs = ct.create_string_buffer(pack_words([Q]), 8)
        output = ct.create_string_buffer(b"\xa5" * 8, 8)
        too_large = ct.create_string_buffer((1 << 20) + 1)
        for pointer, size, destination, expected in [
                (weights, 16, weights, 4), (weights, 16, inputs, 4),
                (None, 16, output, 2), (too_large, len(too_large), output, 1)]:
            before = tuple(bytes(b) for b in (weights, inputs, output, too_large))
            status = self.native._call(1, 1, 1, pointer, size, inputs, 8, destination, 8)
            self.assertEqual((status >> 32, status & 0xffffffff), (expected, 0))
            self.assertEqual(tuple(bytes(b) for b in (weights, inputs, output, too_large)), before)

    def test_host_domain_and_image_identity(self):
        before = self.native.calls
        for weights, rows in [([], [[0]]), ([[0, Q]], [[Q + 1]]),
                              ([[WEIGHT_OFFSET + 1, Q]], [[0]]),
                              ([[True, Q]], [[0]]), ([[0, Q]], [[0.0]]),
                              ([[0, Q]], [[0, 0]])]:
            with self.assertRaises(ValueError):
                self.native.scores(weights, rows)
        self.assertEqual(self.native.calls, before)
        with self.assertRaises(ValueError):
            SimplexReadout(IMAGE, expected_sha256="0" * 64)


if __name__ == "__main__":
    unittest.main()
