import hashlib
import unittest

import numpy as np

from square_root_stats import SquareRootStats, coordinate_id


def digest(value):
    return hashlib.sha256(str(value).encode()).hexdigest()


class SquareRootTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(67)
        self.x = np.column_stack((rng.normal(size=(17, 5)), np.ones(17)))
        self.y = rng.normal(size=17)
        self.ids = tuple(digest(i) for i in range(17))
        self.coord = coordinate_id(
            digest("encoder"), digest("normalizer"), digest("target")
        )

    def shard(self, a, b):
        return SquareRootStats.from_rows(
            self.x[a:b], self.y[a:b], self.coord, self.ids[a:b]
        )

    def test_small_shards_preserve_entire_objective(self):
        # The first shard has fewer rows than columns, including the target.
        combined = self.shard(0, 2).merge(self.shard(2, 9)).merge(self.shard(9, 17))
        for w in (np.zeros(6), np.arange(6) / 3.0, np.arange(6) ** 2):
            direct = np.linalg.norm(self.x @ w - self.y) ** 2
            compressed = np.linalg.norm(combined.factor @ np.r_[w, -1.0]) ** 2
            self.assertAlmostEqual(direct, compressed, delta=1e-10 * max(1.0, direct))

    def test_merge_order_and_single_regularizer(self):
        a, b, c = self.shard(0, 2), self.shard(2, 9), self.shard(9, 17)
        for lam in (0.0, 1e-4, 1.0):
            penalty = np.diag(np.r_[np.ones(5), 0.0])
            expected = np.linalg.lstsq(
                np.vstack((self.x, np.sqrt(17 * lam) * penalty)),
                np.r_[self.y, np.zeros(6)],
                rcond=1e-12,
            )[0]
            for merged in (a.merge(b).merge(c), c.merge(b.merge(a))):
                actual, _, _ = merged.solve(lam, 1e-12)
                np.testing.assert_allclose(actual, expected, rtol=1e-11, atol=1e-11)

    def test_duplicate_and_overlap_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "overlapping"):
            self.shard(0, 10).merge(self.shard(9, 17))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            SquareRootStats.from_rows(self.x, self.y, self.coord, (self.ids[0],) * 17)

    def test_coordinates_and_arithmetic_cannot_be_mixed(self):
        b = SquareRootStats.from_rows(
            self.x[8:], self.y[8:], digest("other"), self.ids[8:]
        )
        with self.assertRaisesRegex(ValueError, "incompatible"):
            self.shard(0, 8).merge(b)
        b = SquareRootStats.from_rows(
            self.x[8:], self.y[8:], self.coord, self.ids[8:], np.float32
        )
        with self.assertRaisesRegex(ValueError, "incompatible"):
            self.shard(0, 8).merge(b)

    def test_rank_deficient_and_nonfinite_inputs(self):
        x = np.column_stack((np.ones(17), np.ones(17)))
        stats = SquareRootStats.from_rows(x, self.y, self.coord, self.ids)
        actual, rank, _ = stats.solve(0.0, 1e-12)
        expected = np.linalg.lstsq(x, self.y, rcond=1e-12)[0]
        self.assertEqual(rank, 1)
        np.testing.assert_allclose(actual, expected, atol=1e-12)
        for value in (float("nan"), float("inf")):
            bad = self.y.copy()
            bad[0] = value
            with self.assertRaises(ValueError):
                SquareRootStats.from_rows(self.x, bad, self.coord, self.ids)
        for value in (-1.0, float("nan")):
            with self.assertRaises(ValueError):
                stats.solve(value, 1e-12)


if __name__ == "__main__":
    unittest.main()
