"""Positive identity tests for the small contribution encoding."""
from itertools import permutations
import unittest

import numpy as np

if __package__:
    from . import exact_ridge as exact
    from . import projected_ridge as pg
else:
    import exact_ridge as exact
    import projected_ridge as pg


class ProjectionTests(unittest.TestCase):
    def same(self, x, y, rank):
        ref = exact.contribute(x, y)
        a, b = exact.layout(ref)[2:]
        msg = pg.project(ref)
        self.assertEqual(msg[:4], b"PGP1")
        self.assertEqual(msg[9], rank)
        self.assertEqual(len(msg), 10 + rank + a*(49*rank-rank*(rank-1)//2) + 10*rank*b)
        self.assertLess(len(msg), len(ref))
        self.assertEqual(pg.restore(msg), ref)
        return msg

    def test_all_ranks(self):
        for n in range(1, 9):
            for r in range(1, n+1):
                with self.subTest(n=n, rank=r):
                    x = np.zeros((n, 48), dtype="<f4")
                    # r-1 independent axes and the intercept. Last row has no features.
                    for i in range(r-1):
                        x[i, 41+i] = (-2.) ** (i-4)
                    msg = self.same(x, np.arange(n), r)
                    self.assertEqual(msg[10:10+r], bytes([*range(41, 40+r), 48]))

    def test_common_features_mixed_targets(self):
        x = np.full((8, 48), -0.125, dtype="<f4")
        self.same(x, np.array([5, 5, 7, 9, 3, 3, 3, 1]), 1)

    def test_sparse_dependence(self):
        x = np.zeros((7, 48), dtype="<f4")
        x[:, 7] = np.arange(7)
        x[:, 9] = x[:, 7] * -0.5
        x[:, 19] = x[:, 7] ** 2
        x[:, 33] = x[:, 19] + x[:, 7]
        msg = self.same(x, np.arange(7), 3)
        self.assertEqual(msg[10:13], bytes([7, 19, 48]))

    def test_large_and_small_exact_dyadics(self):
        x = np.zeros((4, 48), dtype="<f4")
        x[0, 0] = np.finfo("f4").smallest_subnormal
        x[1, 1] = np.finfo("f4").max
        x[2, 2] = -np.finfo("f4").max
        self.same(x, np.array([0, 7, 8, 9], dtype=np.uint8), 4)

    def test_integer_oracle(self):
        rng = np.random.default_rng(461)
        x = rng.integers(-1000, 1001, (8, 48)).astype("<f4")
        x[:, :8] = np.eye(8)
        y = np.arange(8)
        packet = self.same(x, y, 8)
        g, b = exact.round_once(pg.restore(packet))
        design = np.column_stack((x.astype(np.int64), np.ones(8, dtype=np.int64)))
        np.testing.assert_array_equal(g, design.T @ design)
        np.testing.assert_array_equal(b, design.T @ np.eye(10, dtype=np.int64)[y])

    def test_regrouping(self):
        rng = np.random.default_rng(240)
        x = rng.normal(size=(8, 48)).astype("<f4")
        y = rng.integers(10, size=8)
        expected = pg.project(exact.contribute(x, y))
        slots = []
        for i, ids in enumerate(np.array_split(np.arange(8), 3)):
            msg = pg.project(exact.contribute(x[ids], y[ids]))
            slots.append((i, pg.restore(msg)))
        for order in permutations(slots):
            self.assertEqual(pg.project(exact.merge(order, [3, 3, 2])), expected)

    def test_repeated_subtree(self):
        x = np.eye(4, 48, dtype="<f4")
        y = np.arange(4)
        a = pg.restore(self.same(x, y, 4))
        b = pg.restore(self.same(x, y+1, 4))
        merged = exact.merge([(0, a), (1, b)], [4, 4])
        self.assertEqual(pg.project(merged), self.same(np.vstack((x, x)), np.r_[y, y+1], 4))

    def test_larger_batches_use_exact_merge(self):
        body = exact.contribute(np.zeros((9, 48), dtype="<f4"), np.arange(9))
        self.assertEqual(exact.layout(body).rows, 9)
        with self.assertRaises(ValueError):
            pg.project(body)


if __name__ == "__main__":
    unittest.main()
