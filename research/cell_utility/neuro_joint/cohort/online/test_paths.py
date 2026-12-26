"""Synthetic checks for timing, prediction, path prior and exact local updating."""
import itertools
import unittest

import numpy as np

from .paths import ARMS, FIRST, G, Ridge, frontier, probabilities, replay, substitute, transition


class Paths(unittest.TestCase):
    def test_both_binary_losses(self):
        rng = np.random.default_rng(131)
        p = rng.random((64, 14, 23))
        p[:, :, :3] = [0., .5, 1.]
        w = rng.dirichlet(np.ones(14), 64)
        q = substitute(p, w)
        for y in (0., 1.):
            e = (w[:, :, None]*np.exp(-2*(p-y)**2)).sum(axis=1)
            self.assertTrue(((q-y)**2 <= -.5*np.log(e) + 1e-12).all())
        np.testing.assert_allclose(q[:, :3], p[:, 0, :3], atol=1e-12)
        y = rng.integers(0, 2, (64, 23))
        u = ((q-y)**2).mean(axis=1)
        z = ((p-y[:, None])**2).mean(axis=2)
        self.assertTrue((u <= -.5*np.log((w*np.exp(-2*z)).sum(axis=1))+1e-12).all())

    def test_direct_path_sum(self):
        rng = np.random.default_rng(132)
        sample = rng.random((9, 2))
        state = FIRST[None].copy()
        for t, losses in enumerate(sample, 1):
            likelihood = np.zeros(2)
            for arm, mass in enumerate((.75, .125)):
                survival = np.exp(-2*sample[:t-1, arm].sum())
                likelihood[arm] += (mass+.0625/t)*survival
                for r in range(1, t):
                    path = sample[:r, arm].sum()+sample[r:t-1, 1-arm].sum()
                    likelihood[1-arm] += .0625*np.exp(-2*path)/(r*(r+1))
            np.testing.assert_allclose(np.ravel(probabilities(state)), likelihood/likelihood.sum())
            state = transition(state, losses[None], t)

    def test_recursive_ridge(self):
        rng = np.random.default_rng(133)
        x, y, prior = rng.normal(size=(8, 7)), rng.integers(0, 2, 8), rng.normal(size=(4, 7))
        gram = x.T @ x
        a, b = gram+4*np.eye(7), x.T @ y + 4*prior
        ridge = Ridge(gram, 4., np.linalg.solve(a, b.T).T)
        for n in (4, 3, 9, 1):
            x, y = rng.normal(size=(n, 7)), rng.integers(0, 2, n)
            raw = ridge.predict(x)
            ridge.observe(x, y, raw)
            a += (x.T @ x)/n
            b += x.T @ y/n
            np.testing.assert_allclose(ridge.beta, np.linalg.solve(a, b.T).T, atol=1e-11)
            np.testing.assert_allclose(ridge.c, np.linalg.inv(a), atol=1e-11)

    def test_all_switches(self):
        rng = np.random.default_rng(134)
        values = rng.uniform(.4, .6, size=(8, 2, len(ARMS)))
        values[:, :, 0] = values[:, :, 4] = .39
        candidates = rng.uniform(.4, .6, size=(8, 2, G+1))
        candidates[:, :, 0] = values[:, :, 1]
        rows = frontier(values, candidates)
        paths = []
        for t, a in itertools.product(range(9), [1, 3]):
            paths.append(values[:t, :, a].sum(axis=0)+values[t:, :, 4-a].sum(axis=0))
        regret = values[:, :, 0].sum(axis=0)-np.min(paths, axis=0)
        self.assertAlmostEqual(rows["best_switch"]["mean_terminal"], regret.mean())

    def test_rejected_group_equals_baseline(self):
        rng = np.random.default_rng(135)
        seq = [(rng.normal(size=(n, 7)), rng.integers(0, 2, n)) for n in (7, 5, 1, 6, 2)]
        models = rng.normal(size=(2, G+5, 7))
        models[:, G+3] = 0.
        row = replay(seq, np.eye(7), models, np.zeros((2, 4), int), np.zeros((2, 4)))
        for k in (1, 2, 3):
            self.assertAlmostEqual(row["brier"][0], row["brier"][k])
        self.assertAlmostEqual(row["adoption"]["active"], 0.)
        self.assertAlmostEqual(row["adoption"]["last_mass"], .1875)

    def test_worst_case_violation_detected(self):
        a = np.zeros((2, 5, len(ARMS)))
        a[0, :, 0] = .2
        with self.assertRaisesRegex(ValueError, "prefix guarantee"):
            frontier(a, np.zeros((2, 5, G+1)))
