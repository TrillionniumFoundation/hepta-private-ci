"""Numerical qualification with a separate linear-programming extremum oracle."""

import math
import unittest

import numpy as np
from scipy.optimize import linprog

from robust_joint import (FrozenJointSupport, JointAtom, anytime_tv_radius,
                          entropic_value, tv_entropic_bounds)


def lp_extreme(probabilities, payoffs, eta, radius, *, maximize):
    p, x = np.asarray(probabilities), np.asarray(payoffs)
    size = len(p)
    objective = np.r_[np.exp(-eta * (x - x.min())), np.zeros(size)]
    if maximize:
        objective = -objective
    # Variables are q and d; d >= |q-p|, sum(d) <= 2*TV.
    inequalities = np.vstack([np.c_[np.eye(size), -np.eye(size)],
                               np.c_[-np.eye(size), -np.eye(size)],
                               np.r_[np.zeros(size), np.ones(size)][None, :]])
    result = linprog(objective, A_ub=inequalities,
                     b_ub=np.r_[p, -p, 2 * radius],
                     A_eq=np.r_[np.ones(size), np.zeros(size)][None, :],
                     b_eq=[1.0], bounds=[(0, None)] * (2 * size), method="highs")
    if not result.success:
        raise AssertionError(result.message)
    return result.x[:size]


class RobustJointTests(unittest.TestCase):
    def test_sorted_transport_matches_independent_lp(self):
        rng = np.random.default_rng(884120)
        for size in (2, 3, 5, 8):
            for _ in range(20):
                p = rng.dirichlet(np.ones(size))
                p[rng.integers(size)] = 0.0
                p /= p.sum()
                x = rng.uniform(-2, 3, size)
                eta, radius = float(rng.uniform(0.05, 2)), float(rng.random())
                result = tv_entropic_bounds(p, x, eta, radius)
                for maximize, law, value in [(True, result.lower_law, result.lower),
                                             (False, result.upper_law, result.upper)]:
                    q_lp = lp_extreme(p, x, eta, radius, maximize=maximize)
                    self.assertAlmostEqual(value, entropic_value(q_lp, x, eta), places=8)
                    self.assertLessEqual(sum(abs(a-b) for a, b in zip(law, p))/2,
                                         radius + 1e-12)

    def test_extremes_shift_scaling_and_small_risk(self):
        p, x = [0.2, 0, 0.8], [-3.0, -6.0, 2.0]
        original = tv_entropic_bounds(p, x, 0.8, 0.2)
        shifted = tv_entropic_bounds(p, [v + 7 for v in x], 0.8, 0.2)
        scaled = tv_entropic_bounds(p, [v / 4 for v in x], 3.2, 0.2)
        self.assertAlmostEqual(shifted.lower, original.lower + 7)
        self.assertAlmostEqual(scaled.upper * 4, original.upper)
        full = tv_entropic_bounds(p, x, 0.8, 1)
        self.assertAlmostEqual(full.lower, min(x))
        self.assertAlmostEqual(full.upper, max(x))
        self.assertAlmostEqual(entropic_value(p, x, 1e-10), np.dot(p, x), places=8)
        self.assertEqual(entropic_value([0, 1], [-1e6, 42.0], 100.0), 42.0)

    def test_unseen_adverse_atom_changes_action(self):
        support = FrozenJointSupport("v1", "refine", (JointAtom(-8.0, "end"),
                                                       JointAtom(1.5, "end")))
        interval = support.interval((0, 1000), {"end": 0.0}, eta=1,
                                    row_count=1, alpha=0.05, kernel_revision="v1")
        safe = 0.4
        self.assertGreater(interval.nominal, safe)
        self.assertLess(interval.lower, safe)
        self.assertGreater(interval.lower_law[0], 0.0)
        # Omitting the declared bad atom would make K=1 return an invalid zero radius.
        self.assertEqual(anytime_tv_radius(1000, 1, 1, 0.05), 0.0)

    def test_scope_failures_and_missing_continuation_reject(self):
        support = FrozenJointSupport("v1", "a", (JointAtom(-1.0, "bad"),
                                                 JointAtom(1.0, "good")))
        with self.assertRaises(ValueError):
            support.count([JointAtom(-2.0, "new")], kernel_revision="v1")
        with self.assertRaises(ValueError):
            support.count([], kernel_revision="v2")
        for counts, continuation, revision in [((0, 0), {"bad": 0, "good": 0}, "v1"),
                                               ((0, 1), {"good": 0}, "v1"),
                                               ((0, 1), {"bad": 0, "good": 0}, "v2")]:
            with self.assertRaises(ValueError):
                support.interval(counts, continuation, eta=1, row_count=1,
                                 alpha=.05, kernel_revision=revision)
        for args in [(0, 2, 1, .05), (1, 2, 0, .05), (1, 2, 1, 0),
                     (True, 2, 1, .05), (1, 0, 1, .05)]:
            with self.assertRaises(ValueError):
                anytime_tv_radius(*args)
        for eta, radius in [(0, .1), (float("nan"), .1), (1, -.1), (1, 1.1)]:
            with self.assertRaises(ValueError):
                tv_entropic_bounds([.5, .5], [0, 1], eta, radius)

    def test_data_dependent_continuation_is_enclosed_on_same_law_event(self):
        rng = np.random.default_rng(501)
        p = np.array([.1, .3, .6])
        counts = rng.multinomial(400, p)
        p_hat = counts / counts.sum()
        radius = sum(abs(p - p_hat)) / 2 + 1e-12
        # Deliberately fit many continuation vectors to the same empirical row.
        for _ in range(40):
            x = rng.normal(size=3) + 10 * (p_hat - p)
            bounds = tv_entropic_bounds(p_hat, x, 1.2, radius)
            true_value = entropic_value(p, x, 1.2)
            self.assertLessEqual(bounds.lower, true_value + 1e-12)
            self.assertGreaterEqual(bounds.upper, true_value - 1e-12)


if __name__ == "__main__":
    unittest.main()
