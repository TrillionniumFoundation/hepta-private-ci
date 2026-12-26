from fractions import Fraction
import unittest

import numpy as np
import projection_device as w
import projection_frames as f


class Device(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(92)
        self.x = rng.integers(-18000, 18000, size=(192, 16))
        self.y = rng.integers(-30000, 30000, size=(192, 15))
        self.z = rng.integers(-2250, 2250, size=(345, 16))
        self.protect = (self.z.T@self.z).tolist()
        self.parts = []
        for i in range(3):
            x, y = self.x[64*i:64*i+64], self.y[64*i:64*i+64]
            data = w.encode(np.c_[x, y].ravel().tolist(), "i")
            raw = w.products(data, 15, 64)
            self.assertEqual(raw, f.moments(x, y))
            self.parts.append(dict(role=i, contract="a"*64, n=64, moments=w.encode(raw, "q")))

    def merge(self, parts, drop=1):
        return w.aggregate(parts, 3, drop, "a"*64, 15, self.protect)

    def test_removal(self):
        data = self.merge(self.parts)
        for keep, tag in [([0, 1, 2], "full"), ([0, 2], "removed")]:
            ind = [64*k+j for k in keep for j in range(64)]
            x, y, z = self.x[ind], self.y[ind], self.z
            g = x.T@x/len(x)
            expected = np.linalg.solve(g + z.T@z/len(z) + np.trace(g)/16*np.eye(16), x.T@y/len(x))
            actual = np.array(w.decode(data[tag]["q24"], "i", 240)).reshape(16, 15)
            np.testing.assert_equal(actual, np.rint(expected*w.Q))

    def test_duplicate_version_and_absent_source(self):
        a, b, c = self.parts
        self.assertRaises(ValueError, self.merge, [a, b, a])
        self.assertRaises(ValueError, self.merge, [a, b])
        self.assertRaises(ValueError, self.merge, [a, b, dict(c, contract="b"*64)])
        self.assertRaises(ValueError, self.merge, [a, b, c], 3)
        self.assertRaises(ValueError, self.merge, [a, b, c], 4)
        self.assertRaises(ValueError, self.merge, [a, b, dict(c, n=1)])
        self.assertRaises(ValueError, w.products, w.encode([2**24]*32, "i"), 0, 2)

    def test_rounding(self):
        for n in range(-31, 32):
            for d in range(1, 10):
                self.assertEqual(w.nearest(n, d), round(Fraction(n, d)))
        self.assertRaises(ValueError, f.quantize, np.array([1.e18]))

    def test_rank_deficient(self):
        x = np.ones((64, 16), dtype=int)
        y = np.ones((64, 15), dtype=int)
        train = (x.T@np.c_[x, y]).tolist()
        ans = w.solve(train, 64, np.zeros((16, 16), dtype=int).tolist(), 345)
        self.assertEqual(w.decode(ans["q24"], "i", 240), (round(Fraction(w.Q, 17)),)*240)
