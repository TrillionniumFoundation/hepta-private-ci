import unittest
from fractions import Fraction as F

import numpy as np
from exact import optimize
from live_request import request
from nine_data import WHITELIST
from policy_tree import MENU, Tree, lookup
from recursive_value import branch, estimate, solve
from test_generator import fixture

import product as pr


class Aggregate(unittest.TestCase):
    def test_change(self):
        x, y = [np.zeros((4, len(MENU))) for _ in range(2)]
        a = np.array([0, 2])
        b = np.array([1, 3])
        x[:, 0] = 0.10
        x[a, 5] = 0.20
        x[b, 5] = 0.01
        y[b, 0] = 0.20
        y[b, 5] = 0.20
        tab = {1: ([1] * 4, x), 2: ([1] * 4, y)}
        p = pr.Product(tab, "commit")
        d, r, g = optimize(p)
        self.assertEqual(d.support[0].tree, (Tree(0),) * 2)
        self.assertGreater(r.h, d.h)
        self.assertAlmostEqual(float(r.h), 0.0919875)
        self.assertAlmostEqual(float(d.h), 0.0875)
        self.assertEqual(g[-1], 0)
        self.assertEqual(lookup(r.support[0].tree[0])[0].tolist(), [5] * 4)
        sol = pr.decide(tab, Tree(1, False, (Tree(5),)), "commit")
        self.assertLess(sol["independent"], sol["baseline"])
        self.assertEqual(sol["baseline"], sol["deploy"])
        self.assertTrue(sol["exact"])
        self.assertEqual(sol["calls"], 2)

    def test_brute_force(self):
        rng = np.random.default_rng(867)
        for _ in range(8):
            tab = {
                k: (rng.integers(1, 8, 4), rng.integers(-5, 25, (4, len(MENU))) / 100)
                for k in (1, 3)
            }
            p = pr.Product(tab, "commit")
            d, r, g = optimize(p)
            share = np.array(p.share, dtype=float)
            q = sum(
                s[:, None] * t[1] for s, t in zip(share, tab.values(), strict=True)
            )  # diagonal only
            self.assertEqual(q.shape, (4, 99))
            X = (
                tab[1][1][:, :, None] * share[0, :, None, None]
                + tab[3][1][:, None, :] * share[1, :, None, None]
            )
            z = np.array(p.p, dtype=float)
            exact = np.einsum("i,ijk->jk", z, X - X * X)
            self.assertLessEqual(float(d.h), exact.max() + 1e-14)
            self.assertGreaterEqual(float(r.h), exact.max() - 1e-14)
            slope = z * (1 - 2 * np.array(r.q, dtype=float))
            self.assertAlmostEqual(
                np.einsum("i,ijk->jk", slope, X).max(), float(p.tangent(r.q, r))
            )
            self.assertEqual(g[-1], F(0))

    def test_root_identity(self):
        raw, _, law = fixture(64)
        tab = np.random.default_rng(125).uniform(-0.04, 0.24, (len(law.b), 99))
        baseline = estimate(law, tab)
        _, rule = solve(baseline)
        _, v, _ = branch(baseline, rule)
        for info in pr.observed(raw, pr.threshold(raw)).values():
            for b, market in enumerate(pr.split(law, tab, info)):
                out = pr.decide(market, rule[b], "flex")
                self.assertAlmostEqual(out["baseline"], v[b], places=13)
                self.assertGreaterEqual(out["deploy"], out["baseline"])
                self.assertGreaterEqual(out["deploy"], out["independent"])
                self.assertGreaterEqual(out["upper"], out["deploy"])

    def test_initial_only(self):
        raw, _, _ = fixture(12)
        cut = pr.threshold(raw)
        original = pr.observed(raw, cut)
        for k in range(24):
            req, _ = request(raw, k % 12, k >= 12)
            allowed = (
                WHITELIST[req.letter] if req.letter >= 0 else np.ones(9, dtype=bool)
            )
            info = pr.classify(allowed[None], pr.energy(req.open().audio) >= cut)
            for mode, val in original.items():
                self.assertEqual(info[mode][0], val[k])
        raw["frames"][:] = 0
        raw["wav"][:, 12:] = 0
        updated = pr.observed(raw, cut)
        for k in original:
            np.testing.assert_array_equal(updated[k], original[k])
        raw["script"][:] = 0
        for k, v in pr.observed(raw, cut).items():
            np.testing.assert_array_equal(v[:12], original[k][:12])


if __name__ == "__main__":
    unittest.main()
