"""Synthetic PGX1 checks. No data files or trained model needed."""

from fractions import Fraction
from itertools import permutations
import math
import struct
import unittest

import numpy as np

if __package__:
    from . import exact_ridge as er
else:
    import exact_ridge as er


def rational_oracle(x, y):
    rows = [[Fraction(float(v)) for v in row] + [Fraction(1)] for row in x]
    cols = list(zip(*rows, strict=True))
    gram = [[float(sum(a * b for a, b in zip(left, right, strict=True)))
             for right in cols] for left in cols]
    rhs = [[float(sum(a for a, label in zip(col, y, strict=True) if label == j))
            for j in range(10)] for col in cols]
    return np.array(gram), np.array(rhs)


def fixture(n):
    rng = np.random.default_rng(144)
    x = rng.normal(size=(n, 48)).astype("<f4")
    labels = rng.integers(0, 10, size=n, dtype=np.int32)
    return x, labels


class ExactRidgeTests(unittest.TestCase):
    def check_oracle(self, x, y):
        computed = er.round_once(er.contribute(x, y))
        reference = rational_oracle(x, y)
        for found, expected in zip(computed, reference, strict=True):
            self.assertEqual(found.tobytes(), expected.tobytes())

    def test_rational_moments(self):
        self.check_oracle(*fixture(8))

    def test_extreme_binary32(self):
        words = [0, 0x80000000, 1, 0x807FFFFF, 0x00800000, 0x7F7FFFFF, 0xFF7FFFFF]
        x = np.tile(np.array(words, "<u4").view("<f4")[:, None], (1, 48))
        y = np.arange(len(x), dtype=np.uint8)
        self.assertEqual(er.layout(er.contribute(x, y)).exponent, 149)
        self.check_oracle(x, y)

    def test_strided_features(self):
        x, y = fixture(8)
        self.check_oracle(x[::-1, ::-1], y[::-1])

    def test_ties_to_even(self):
        x = np.zeros((2, 48), dtype="<f4")
        x[0, :2] = 1
        x[1, :2] = [2.0 ** -53, 3 * 2.0 ** -53]
        g, b = er.round_once(er.contribute(x, np.array([4, 4])))
        self.assertEqual(g[0, 48], 1.0)
        self.assertEqual(g[1, 48], 1.0 + 2 * math.ulp(1.0))
        np.testing.assert_array_equal(g[:, 48], b[:, 4])

    def test_order_and_tree(self):
        x, y = fixture(11)
        x[:2] = 1
        x[2:5] = -0.5
        x[-1] = np.finfo(np.float32).smallest_subnormal
        ref = er.contribute(x, y)
        parts = [er.contribute(x[i:j], y[i:j]) for i, j in ((0, 2), (2, 5), (5, 11))]
        for order in permutations(enumerate(parts)):
            self.assertTrue(er.verify_partition(ref, order, [2, 3, 6]))
        first = er.merge(enumerate(parts[:2]), [2, 3])
        self.assertEqual(er.merge([(1, parts[2]), (0, first)], [5, 6]), ref)

    def test_layout_and_single_row(self):
        x = np.zeros((1, 48), "<f4")
        body = er.contribute(x, np.array([9]))
        header = struct.pack("<4sHBBB", b"PGX1", 1, 0, 1, 1)
        self.assertEqual(body, header + bytes(1224) + b"\x01" + bytes(489) + b"\x01")

    def test_sign_width(self):
        for n, width in [(127, 1), (128, 2)]:
            x = np.full((n, 48), -1, "<f4")
            body = er.contribute(x, np.zeros(n, dtype=np.int8))
            self.assertEqual(er.layout(body), er.Layout(n, 0, width, width))
            self.assertEqual(er.round_once(body)[0][0, -1], -n)

    def test_shards_and_orders(self):
        x, y = fixture(64)
        ref = er.contribute(x, y)
        for k in (1, 2, 4, 8):
            for order in (np.arange(64), np.argsort(y, kind="stable")):
                parts = [er.contribute(x[p], y[p]) for p in np.split(order, k)]
                self.assertEqual(er.merge(enumerate(parts), [64 // k] * k), ref)

    def test_different_moments(self):
        x, y = fixture(8)
        reference = er.contribute(x, y)
        self.assertFalse(er.verify_partition(reference, [(0, er.contribute(-x, y))], [8]))

    def test_incomplete_assignment(self):
        body = er.contribute(*fixture(3))
        for slots, counts in (([0], [3, 3]), ([0, 0], [3, 3]), ([0], [4]), ([], []),
                              ([0], [65536]), ([1], [3])):
            with self.assertRaises(ValueError):
                er.merge([(i, body) for i in slots], counts)

    def test_input_domain(self):
        x, y = fixture(8)
        for xx, yy in ((x.astype(float), y), (x[:, :47], y), (x, y[:-1]), (x, y + 10),
                       (x, y.astype(float)), (x[:0], y[:0])):
            with self.assertRaises(ValueError):
                er.contribute(xx, yy)
        for value in (np.nan, np.inf, -np.inf):
            x[0, 0] = value
            with self.assertRaises(ValueError):
                er.contribute(x, y)

    def test_wire_extent(self):
        body = er.contribute(*fixture(2))
        for short in (body[:-1], body[:8], body + bytes(1)):
            with self.assertRaises(ValueError):
                er.round_once(short)


if __name__ == "__main__":
    unittest.main()
