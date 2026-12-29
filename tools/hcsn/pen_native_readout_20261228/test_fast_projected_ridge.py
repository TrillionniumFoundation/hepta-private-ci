"""Synthetic cross-implementation tests for the opt-in integer projection."""

from itertools import permutations
import unittest
from unittest.mock import patch

import numpy as np

if __package__:
    from . import exact_ridge as exact
    from . import projected_ridge as reference
    from . import fast_projected_ridge as fast
else:
    import exact_ridge as exact
    import projected_ridge as reference
    import fast_projected_ridge as fast


class FastProjectionTests(unittest.TestCase):
    def compare(self, x, y, rank=None):
        body = exact.contribute(x, y)
        old = reference.project(body)
        compact = fast.project(body)
        self.assertEqual(old, compact)
        if rank is not None:
            self.assertEqual(compact[9], rank)
        self.assertEqual(reference.restore(compact), body)
        self.assertEqual(fast.restore(old), body)
        return body

    def test_all_small_ranks(self):
        for n in range(1, 9):
            for rank in range(1, n + 1):
                with self.subTest(rows=n, rank=rank):
                    x = np.zeros((n, 48), "<f4")
                    for i in range(rank - 1):
                        x[i, 5 + 6 * i] = (-2.) ** (i - 2)
                        x[:, 6 + 6 * i] = -x[:, 5 + 6 * i]
                    self.compare(x, np.arange(n), rank)

    def test_constant_and_repeated_labels(self):
        for value in (-0.0, -1.25, 8.25, 127.0):
            x = np.full((8, 48), value, dtype="<f4")
            self.compare(x, np.array([3, 3, 3, 9, 9, 5, 7, 0]), 1)

    def test_full_binary32_range(self):
        x = np.zeros((8, 48), "<f4")
        info = np.finfo(np.float32)
        values = [info.max, -info.max, info.smallest_subnormal, -info.smallest_subnormal,
                  info.tiny, -info.tiny, .5]
        for i, v in enumerate(values):
            x[i, i] = v
            x[i, 47 - i] = -v
        self.compare(x, np.arange(8), 8)

    def test_dense_repeated_targets(self):
        r = np.random.default_rng(9811)
        for n in range(1, 9):
            x = r.normal(size=(n, 48)).astype("<f4")
            self.compare(x, r.integers(0, 3, size=n), n)

    def test_exact_dependent_basis(self):
        rng = np.random.default_rng(2409)
        x = rng.integers(-50, 50, size=(8, 48)).astype("<f4")
        x[4:] = 2 * x[:4] - x[[1, 2, 3, 0]]
        self.compare(x, np.arange(8), 4)

    def test_unequal_scales_and_tree(self):
        rng = np.random.default_rng(4321)
        x = rng.integers(-30, 30, size=(8, 48)).astype("<f4")
        x[:3] /= 32
        x[3:6] /= 256
        y = np.arange(8)
        expected = self.compare(x, y, 8)
        chunks = []
        for j, ids in enumerate(np.array_split(np.arange(8), 3)):
            part = exact.contribute(x[ids], y[ids])
            chunks.append((j, fast.restore(reference.project(part))))
        for assignment in permutations(chunks):
            result = exact.merge(assignment, [3, 3, 2])
            self.assertEqual(expected, result)
            self.assertEqual(reference.project(result), fast.project(result))

    def test_border_identity(self):
        rng = np.random.default_rng(372)
        x = rng.integers(-50, 50, size=(12, 8)).astype(object)
        a = x.T @ x
        adj, det = [], 1
        for i in range(8):
            adj, det = fast._border(adj, det, a[i, :i].tolist(), a[i, i])
            self.assertGreater(det, 0)
            expected = np.eye(i + 1, dtype=object) * det
            np.testing.assert_array_equal(a[:i + 1, :i + 1] @ adj, expected)

    def test_sender_checks_the_return(self):
        body = exact.contribute(np.eye(8, 48, dtype="<f4"), np.arange(8))
        with patch.object(fast, "restore", return_value=b"") as decoder:
            with self.assertRaises(ValueError):
                fast.project(body)
            decoder.assert_called_once()

    def test_receiver_uses_full_layout_validation(self):
        body = exact.contribute(np.eye(5, 48, dtype="<f4"), np.arange(5))
        compact = reference.project(body)
        with patch.object(exact, "layout", wraps=exact.layout) as check:
            self.assertEqual(fast.restore(compact), body)
            check.assert_called_once_with(body)

    def test_larger_blocks_keep_pg_x1(self):
        body = exact.contribute(np.zeros((9, 48), "<f4"), np.arange(9))
        for module in [reference, fast]:
            with self.assertRaises(ValueError):
                module.project(body)


if __name__ == "__main__":
    unittest.main()
