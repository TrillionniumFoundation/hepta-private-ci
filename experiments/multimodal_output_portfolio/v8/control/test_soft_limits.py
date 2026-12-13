"""Independent joint-mask and complete deterministic-tree checks for soft.py."""
from itertools import combinations, product
from math import comb, log
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from recourse import TILES, derivative, solve
from soft import cond_derivative, soft_late, soft_policy


COLD = (np.finfo(float).smallest_subnormal, 1.e-300, 1.e-16)
HOT = (1.e20, 1.e100, np.finfo(float).max)


def legal(cap):
    masks = np.array(list(product(range(8), repeat=4)))
    return masks[TILES[masks].sum(-1) <= cap]


def marginal(masks):
    return np.stack([np.bincount(row, minlength=8) for row in masks.T]) / len(masks)


class SoftLimits(unittest.TestCase):
    def test_integer_probabilities_keep_fractional_gradients(self):
        prob = np.zeros(4, dtype=int)
        q = np.zeros((4, 2), dtype=int)
        late = np.ones((4, 2, 2, 8))
        late[:, 1] += .3
        late[:, :, 1] += .2
        tab = np.ones(4, int), np.ones((4, 2), int), late, prob, q
        for tau in (.1,) + COLD + HOT:
            with self.subTest(tau=tau):
                val, grad, mean, kl = soft_policy(tab, tau, h=4, grad=True)
                self.assertAlmostEqual(val, 4., places=11)
                self.assertAlmostEqual(mean, 4., places=11)
                self.assertLess(kl, 1.e-11)
                self.assertTrue(all(g.dtype == np.float64 for g in grad))
                np.testing.assert_allclose(grad[3], .3, rtol=0., atol=1.e-12)
                np.testing.assert_allclose(grad[4][:, 0], .2, rtol=0., atol=1.e-12)
                np.testing.assert_array_equal(grad[4][:, 1], 0.)
        np.testing.assert_allclose(cond_derivative(np.array([[1]]), [[1., 1.75]]), .75)

    def test_uniform_ties_all_capacities(self):
        table = np.ones((4, 8), dtype=int)
        for cap in (4, 100, 772, 1220):
            expected = marginal(legal(cap))
            for tau in COLD + HOT:
                with self.subTest(cap=cap, tau=tau):
                    value, grad = soft_late(table, cap, tau, True)
                    self.assertEqual(value, 4.)
                    np.testing.assert_allclose(grad, expected, atol=2.e-14)
                    np.testing.assert_allclose(grad.sum(-1), 1., atol=2.e-14)

    def test_near_zero_kl_at_intermediate_temperatures(self):
        tab = (np.ones(4), np.ones((4,2)), np.ones((4,2,2,8)),
               np.full(4, .5), np.full((4,2), .5))
        for tau in (1.e-5, 2.e-5, .0002, .001, .1, 1.):
            with self.subTest(tau=tau):
                value, _, mean, kl = soft_policy(tab, tau, h=4, grad=True)
                self.assertAlmostEqual(value, 4., places=11)
                self.assertAlmostEqual(mean, 4., places=11)
                self.assertGreaterEqual(kl, 0.)
                self.assertLess(kl, 1.e-11)

    def test_incompatible_pair_minima(self):
        # The unconstrained minima of the two pairs cannot be combined.
        x = np.full((4, 8), 5)
        x[:, -1] = 1
        masks = legal(772)
        costs = x[np.arange(4), masks].sum(-1)
        self.assertGreater(costs.min(), 4)
        for tau in COLD:
            with self.subTest(tau=tau):
                value, grad = soft_late(x, 772, tau, True)
                self.assertAlmostEqual(value, costs.min(), places=12)
                np.testing.assert_allclose(grad, marginal(masks[costs == costs.min()]), atol=2.e-14)

    def test_ties_preserve_continuation_multiplicity(self):
        # Hard values coincide at every S,T, but some T admit more optimal
        # joint masks. A scalar soft value rounded to the hard value loses this.
        n, h, cap = 7, 6, 772
        masks = legal(cap)
        e, m = np.ones(n, int), np.ones((n, 2), int)
        late = 1 + (np.arange(8)[None, :] > np.arange(n)[:, None])
        late = np.broadcast_to(late[:, None, None, :], (n, 2, 2, 8))
        p, q = np.zeros(n, int), np.zeros((n, 2), int)
        total = 0
        de, dm, dl = np.zeros(n), np.zeros(n), np.zeros((n, 8))
        for s in combinations(range(n), h):
            for t in combinations(s, 4):
                cost = late[np.array(t), 0, 0, masks].sum(-1)
                keep = masks[cost == 4]
                total += len(keep)
                de[list(set(range(n)) - set(s))] += len(keep)
                dm[list(set(s) - set(t))] += len(keep)
                for j, row in enumerate(t):
                    dl[row] += np.bincount(keep[:, j], minlength=8)
        expected_kl = log(comb(n, h) * comb(h, 4) * len(masks) / total)
        for tau in COLD:
            with self.subTest(tau=tau):
                value, grad, mean, kl = soft_policy((e, m, late, p, q), tau, h, cap, True)
                self.assertAlmostEqual(value, n, places=11)
                self.assertAlmostEqual(mean, n, places=11)
                self.assertAlmostEqual(kl, expected_kl, places=11)
                np.testing.assert_allclose(grad[0], de / total, atol=5.e-14)
                np.testing.assert_allclose(grad[1][:, 0], dm / total, atol=5.e-14)
                np.testing.assert_allclose(grad[2][:, 0, 0], dl / total, atol=5.e-14)

    def test_hot_uniform_moment_and_kl_asymptotic(self):
        masks = legal(772)
        x = np.random.default_rng(321).integers(1, 18, (4, 8))
        costs = x[np.arange(4), masks].sum(-1)
        tab = (np.ones(4), np.ones((4, 2)), np.broadcast_to(
            x[:, None, None, :], (4, 2, 2, 8)), np.zeros(4), np.zeros((4, 2)))
        for tau in HOT:
            with self.subTest(tau=tau):
                value, grad, mean, kl = soft_policy(tab, tau, h=4, grad=True)
                self.assertAlmostEqual(value, costs.mean(), places=11)
                self.assertAlmostEqual(mean, costs.mean(), places=11)
                self.assertAlmostEqual(mean + tau*kl, value, places=11)
                np.testing.assert_allclose(grad[2][:, 0, 0], marginal(masks), atol=5.e-14)
                if tau < 1.e150:
                    self.assertAlmostEqual(kl*tau*tau, costs.var()/2., places=10)

    def test_unique_hard_tree_and_mass_derivatives(self):
        n, h, cap = 6, 5, 772
        rng = np.random.default_rng(17569)
        tab = tuple(rng.uniform(.1, .9, size) for size in
                    ((n,), (n, 2), (n, 2, 2, 8), (n,), (n, 2)))
        hard = solve(*tab, cap=cap, h=h)
        value, grad, actual, kl = soft_policy(tab, 1.e-16, h, cap, True)
        self.assertAlmostEqual(value, hard["value"], places=11)
        self.assertAlmostEqual(actual, hard["value"], places=11)
        self.assertAlmostEqual(kl, log(comb(n,h)*comb(h,4)*len(legal(cap))), places=10)
        for a, b in zip(grad, derivative(*tab, hard, cap)):
            np.testing.assert_allclose(a, b, rtol=1.e-10, atol=5.e-13)
        self.assertEqual(value, soft_policy(tab, 1.e-16, h, cap))

    def test_hot_tree_uniform_occupancy_and_mass_gradients(self):
        n, h, cap = 7, 6, 772
        rng = np.random.default_rng(80177)
        tab = tuple(rng.uniform(.1, .9, size) for size in
                    ((n,), (n, 2), (n, 2, 2, 8), (n,), (n, 2)))
        e, m, l, p, q = tab
        # Under uniform S,T each row is early, middle, late with probabilities
        # (n-h)/n, (h-4)/n, 4/n. Legal joint masks are exchangeable in rows.
        b = np.stack((1.-p, p), axis=-1)
        c = np.stack((1.-q, q), axis=-1)
        masks = marginal(legal(cap))[0]
        de = np.full(n, (n-h)/n)
        dm = b * ((h-4)/n)
        dl = (4/n) * b[:, :, None, None] * c[..., None] * masks
        late = l @ masks
        middle = (h-4)/n * m + (4/n) * (late*c).sum(-1)
        dp = middle[:, 1] - middle[:, 0]
        dq = (4/n) * b * (late[:, :, 1] - late[:, :, 0])
        expected = e @ de + (m*dm).sum() + (l*dl).sum()
        for tau in (1.e20, np.finfo(float).max):
            with np.errstate(all="raise"):
                result, grad, mean, kl = soft_policy(tab, tau, h, cap, True)
            self.assertAlmostEqual(result, expected, places=11)
            self.assertAlmostEqual(mean, expected, places=11)
            self.assertAlmostEqual(mean + tau*kl, expected, places=11)
            for a, ref in zip(grad, (de, dm, dl, dp, dq)):
                np.testing.assert_allclose(a, ref, rtol=1.e-11, atol=1.e-13)

    def test_invalid_inputs(self):
        for tau in (0., -1., np.nan, np.inf):
            with self.assertRaises(ValueError):
                soft_late(np.ones((4, 8)), 772, tau)
        with self.assertRaises(ValueError):
            soft_late(np.full((4, 8), np.nan), 772, 1.)


if __name__ == "__main__":
    unittest.main()
