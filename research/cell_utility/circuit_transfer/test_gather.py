from fractions import Fraction as Q
import unittest

import numpy as np

from gather import D, NLOWER, layout, pack, parse_stats, stats, unpack
from laplace import coupled, q24
from root_round import GRID, SCALE, exact_residual, normal, round_witness, solve_root
from test_laplace import small


class RootChecks(unittest.TestCase):
    def test_limb_products(self):
        rng = np.random.default_rng(234)
        _, raw = small()
        a, b = normal(raw, 63, 256)
        z = rng.integers(-(1 << 55), 1 << 55, size=b.shape).astype(object)*(1 << 18)
        z[0, :2] = 8*GRID, -8*GRID
        got = exact_residual(a, z, b)
        np.testing.assert_array_equal(got, a.astype(object)@z-GRID*b.astype(object))

    def test_boundary_and_single(self):
        z = np.array([[-SCALE-SCALE//2, -SCALE//2, SCALE//2, 3*SCALE//2]], dtype=object)
        q, k, _, _ = round_witness(z, z*0)
        np.testing.assert_array_equal(q, [[-2, 0, 0, 2]])
        self.assertEqual(k, 4)
        for n in (2, 3, 7, 25, 65535):
            g = np.zeros((D, D), np.int64)
            rhs = np.zeros((D, 2), np.int64)
            g[-1, -1] = n
            rhs[-1] = [1, n-1]
            actual, proof = solve_root({2: (g, rhs)}, 0, 0)
            self.assertEqual(proof["missing"], 0)
            self.assertEqual(actual[2][-1, 0], round(Q(1 << 24, n+4)))

    def test_codec(self):
        _, raw = small()
        rows = list(map(stats, raw.values()))
        for w in (2, 4):
            packet = pack(rows, w)
            decoded = unpack(packet, len(rows)*len(rows[0]), w)
            np.testing.assert_array_equal(decoded, np.concatenate(rows))
            with self.assertRaises(ValueError):
                unpack(packet[:-1], len(decoded), w)
            for i, row in enumerate(np.split(decoded, 4)):
                for value, expected in zip(parse_stats(row, 3), raw[i]):
                    np.testing.assert_array_equal(value, expected)
        for n in (-1, 65536):
            with self.assertRaises(ValueError):
                pack([np.array([n])], 2)

    def test_direct_and_relay(self):
        _, raw = small()
        for code in [0, 1, 4, 20, 35, 49]:
            mu = 256 if code else 0
            heads, proof = solve_root(raw, code, mu)
            self.assertEqual(proof["missing"], 0)
            np.testing.assert_array_equal(np.stack(list(heads.values())), q24(coupled(raw, code, mu)[0]))
            for offset in range(4):
                a, s = layout(tuple(raw), code, offset, "direct")
                b, t = layout(tuple(raw), code, offset, "tree")
                for i in raw:
                    if b[i] is None:
                        self.assertIsNone(a[i])
                        self.assertEqual(s[i], t[i])
                    else:
                        self.assertIsNone(a[a[i]])
