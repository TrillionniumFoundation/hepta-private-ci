"""Small numerical and ordinary coordination examples. No original data required."""
from dataclasses import replace
import unittest

import numpy as np

if __package__:
    from . import pen_ridge_merge as M
else:
    import pen_ridge_merge as M


class MomentMerge(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(81)
        self.x = np.column_stack([rng.normal(size=(32, 6)), np.ones(32)])
        self.y = np.arange(32) % 10
        self.prior = rng.normal(size=(7, 10))
        self.plan = M.freeze(1, [16, 16], "a"*64, "b"*64, self.prior, 1)
        self.packets = self.messages(self.plan)

    def messages(self, plan):
        borders = np.cumsum([0, *plan.counts])
        return [M.contribute(plan, i, self.x[a:b], self.y[a:b])
                for i, (a,b) in enumerate(zip(borders[:-1], borders[1:]))]

    def solve(self, plan):
        result = M.merge(plan, self.prior, self.messages(plan))
        a = np.vstack([self.x, np.sqrt(plan.strength)*np.eye(7)])
        b = np.vstack([np.eye(10)[self.y], np.sqrt(plan.strength)*self.prior])
        expected = np.linalg.lstsq(a, b, rcond=None)[0]
        self.assertTrue(result.applied)
        self.assertEqual(result.payload_bytes, 714*len(plan.counts))
        self.assertEqual(result.rows_received, 32)
        self.assertLess(result.scaled_residual, 1e-10)
        np.testing.assert_allclose(result.weights, expected, atol=1e-10, rtol=1e-10)

    def test_counts_and_strengths(self):
        for counts in ((32,), (16,16), (8,)*4, (4,)*8, (1,3,11,17)):
            for strength in (0.25, 1., 8.):
                with self.subTest(counts=counts, strength=strength):
                    self.solve(replace(self.plan, counts=counts, strength=strength))

    def test_all_labels_last(self):
        self.y[:] = 9
        self.solve(self.plan)

    def test_rank_deficient_features(self):
        self.x[:, 0] = self.x[:, 3]
        self.x[:, 2] = 0
        self.solve(self.plan)

    def test_order_independent(self):
        a = M.merge(self.plan, self.prior, self.packets)
        b = M.merge(self.plan, self.prior, reversed(self.packets))
        np.testing.assert_array_equal(a.weights, b.weights)

    def test_missing_is_no_edit(self):
        for count in (0,1):
            result = M.merge(self.plan, self.prior, self.packets[:count])
            self.assertFalse(result.applied)
            self.assertEqual(result.missing, tuple(range(count,2)))
            self.assertEqual(result.rows_received, count*16)
            self.assertIsNone(result.scaled_residual)
            self.assertIsNot(result.weights, self.prior)
            np.testing.assert_array_equal(result.weights, self.prior)

    def test_stale_round(self):
        with self.assertRaisesRegex(ValueError, "round identity"):
            M.merge(replace(self.plan, generation=2), self.prior, self.packets)

    def test_basis(self):
        with self.assertRaisesRegex(ValueError, "round identity"):
            M.merge(replace(self.plan, basis_sha="c"*64), self.prior, self.packets)

    def test_prior(self):
        with self.assertRaisesRegex(ValueError, "prior identity"):
            M.merge(self.plan, self.prior+1, self.packets)

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            M.merge(self.plan, self.prior, self.packets*2)

    def test_incomplete_packet(self):
        with self.assertRaisesRegex(ValueError, "packet size"):
            M.merge(self.plan, self.prior, [self.packets[0][:-1]])

    def test_require_intercept(self):
        self.x[0, -1] = 0
        with self.assertRaisesRegex(ValueError, "intercept"):
            self.messages(self.plan)

    def test_label_range(self):
        self.y[0] = 10
        with self.assertRaisesRegex(ValueError, "labels"):
            self.messages(self.plan)

    def test_nonfinite(self):
        self.x[0, 5] = np.inf
        with self.assertRaisesRegex(ValueError, "finite"):
            self.messages(self.plan)


if __name__ == "__main__":
    unittest.main()
