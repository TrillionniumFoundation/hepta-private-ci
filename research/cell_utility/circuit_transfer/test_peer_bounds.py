from fractions import Fraction as Q
import unittest

import numpy as np

from peer_bounds import (D, affine, ceiling, nearest, pack_bounds, packed_map, pack_i32,
                         parse_bounds, parse_i32, q32, restore, restore_map)


class TestPeers(unittest.TestCase):
    def test_ceil(self):
        for i in range(72):
            for n in ((1 << i)-1, 1 << i, (1 << i)+1):
                x = ceiling(n)
                self.assertGreaterEqual(restore(x), n)
                self.assertLess(restore(x)-n, 1 << (x >> 10))
        with self.assertRaises(ValueError):
            ceiling(1 << 72)
        rng = np.random.default_rng(41)
        v = rng.integers(1 << 61, size=(16, 16))
        v = np.tril(v, -1)
        v += v.T.copy()
        self.assertTrue((parse_bounds(pack_bounds(v), 16) >= v).all())

    def test_round_ties(self):
        v = np.arange(-5000, 5001, dtype=np.int64)
        for bits in (1, 2, 8, 12):
            ref = [round(Q(int(z), 1 << bits)) for z in v]
            np.testing.assert_array_equal(nearest(v, bits), ref)

    def test_shared_map(self):
        rng = np.random.default_rng(4)
        for b in (27, 29):
            h = rng.normal(size=(D, D))/100
            a = q32(h+h.T, b)
            d, parent = [q32(rng.normal(size=(D, 16))/20, b) for _ in range(2)]
            m = restore_map(packed_map((a, d)), 16)
            numerator = a.astype(object)@parent.astype(object)
            z = affine(m, parent, b)
            for i, j in np.ndindex(z.shape):
                self.assertEqual(z[i, j], round(Q(numerator[i, j], 1 << b))+d[i, j])
        with self.assertRaises(ValueError):
            affine((np.full_like(a, 1 << 30), d), np.full_like(parent, 1 << 30), b)

    def test_real_ranges(self):
        v = np.array([-(1 << 31), (1 << 31)-1, -1, 1, 0])
        np.testing.assert_array_equal(parse_i32(pack_i32(v), len(v)), v)
        w = np.asfortranarray(np.arange(30).reshape(5, 6))
        np.testing.assert_array_equal(parse_i32(pack_i32(w), w.size), w.ravel())
        with self.assertRaises(ValueError):
            q32(np.array([4.]), 29)
        with self.assertRaises(ValueError):
            parse_i32(pack_i32(v), 6)
