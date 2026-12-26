from fractions import Fraction as Q
import unittest

import numpy as np

from hidden_edit import edit, features, loss, start
from margin import SOFT, T, cap, gentle, keys, predict, routed


class TestMargin(unittest.TestCase):
    def test_integer_grid(self):
        rng = np.random.default_rng(281)
        for i in range(400):
            n, c, t = int(rng.integers(1, 6)), int(rng.integers(2, 17)), int(rng.integers(1, 34))
            a, b = rng.integers(-5, 6, size=(2, n, c))
            def select(k):
                return [max(range(c), key=lambda j: int(x[j])*(t-k)+int(y[j])*k)
                        for x, y in zip(a, b)]
            target = select(0)
            valid = [k for k in range(t+1) if select(k) == target]
            self.assertEqual(valid, list(range(cap(a, b, t)+1)))

    def test_ties_and_ranges(self):
        a = np.array([[0, 1]])
        b = np.array([[1, 0]])
        self.assertEqual(cap(a, b), T//2-1)
        self.assertEqual(cap(b, a), T//2)
        self.assertEqual(cap(a, a), T)
        self.assertEqual(cap(a*0, a), 0)
        for bad in (T+1, False, .5, -1):
            with self.assertRaises(ValueError):
                predict(a, b, bad)
        for bad in (a.astype(float), a*(2**30), np.array([[0, -2**63]]), a[:, :1]):
            with self.assertRaises(ValueError):
                cap(a, bad)

    def test_tags_and_identity(self):
        x = np.c_[np.eye(64), np.ones(64)]
        self.assertEqual(len(set(keys(x))), 64)
        self.assertEqual(int(keys(x)[63]), 1 << 63)
        with self.assertRaises(ValueError):
            keys(x*0.5)
        a, b = np.eye(2, dtype=np.int64), 1-np.eye(2, dtype=np.int64)
        used = np.array([0, 1], dtype=bool)
        for owner in (False, True, None):
            pred = routed(a, b, used, owner, cap(a, b), T)
            self.assertEqual(list(pred["known"]), [1, 0] if owner else [0, 1])
            self.assertEqual(list(pred["novel"]), [1, 1])
            self.assertEqual(list(pred["unknown"]), [0, 1])
        with self.assertRaises(ValueError):
            routed(a, b, used, 1, 0, 0)

    def test_penalized_solution(self):
        rng = np.random.default_rng(12)
        x, g = rng.integers(2, size=(2, 60, 8))
        y = np.eye(5)[rng.integers(5, size=len(x))]
        net = edit(g, y[::-1], start(8, 5), 1)
        before = np.inf
        for w in SOFT:
            fitted, drift, _ = gentle(x, y, g, net, w)
            self.assertLessEqual(drift, before)
            before = drift
            h, p = features(x, net[0]), features(g, net[0])
            design = np.vstack((h, np.sqrt(float(w))*p, 2*np.eye(17)))
            responses = np.vstack((y, np.sqrt(float(w))*p@net[1], 2*net[1]))
            expected = np.linalg.lstsq(design, responses, rcond=None)[0]
            np.testing.assert_allclose(fitted[1], expected, atol=1e-10)
