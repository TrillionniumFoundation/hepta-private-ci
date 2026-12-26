import unittest

import numpy as np

from blend_rule import SPECS, execute, sample_weights, select, surrogate, train
from curves import (
    EDITS,
    FEE,
    FULL,
    MENU,
    STEPS,
    costs,
    features,
    mix,
    visible_curvature,
)


class BlendStudy(unittest.TestCase):
    def test_grid(self):
        x, y = np.meshgrid(np.arange(256, dtype="u1"), np.arange(256, dtype="u1"))
        for k in range(STEPS + 1):
            z = mix(x, y, k)
            expected = np.floor(
                (1 - k / 8) * x.astype(float) + (k / 8) * y.astype(float) + 0.5
            )
            np.testing.assert_array_equal(z, expected)
            np.testing.assert_array_equal(z, mix(y, x, 8 - k))
        for invalid in (-1, 9, True):
            with self.assertRaises(ValueError):
                mix(x, y, invalid)

    def test_truth(self):
        g = np.random.default_rng(18931)
        n = 4
        x, y, t = (
            g.integers(0, 256, size=(n, 5, 32, 32, 3), dtype="u1") for _ in range(3)
        )
        fixed = g.random((n, 2))
        mu, nu, m = costs(x, y, t, fixed)
        np.testing.assert_array_equal(nu, visible_curvature(x, y))
        self.assertTrue(np.isfinite(mu).all())
        for i, (a, b) in enumerate(MENU):
            q = []
            for k, block in [(a, slice(0, 1)), (b, slice(1, None))]:
                delta = (
                    mix(x[:, block], y[:, block], k).astype(float) - t[:, block]
                ) / 255
                q.append(1 / (1 + np.mean(delta**2, axis=(1, 2, 3, 4)) / 0.0025))
            parts = np.column_stack((fixed, *q))
            gross = parts.min(1) / 2 + parts.mean(1) / 2
            price = (4 + int(a > 0) + int(b > 0)) / 128
            np.testing.assert_allclose(
                np.exp(-4 * (gross - price)), m[:, i], rtol=0, atol=1e-14
            )
            self.assertEqual(price, FEE[i])
        z = g.normal(size=(n, 3, 26))
        frames = t[:, :4]
        r, f = features(z, frames, x, y)
        z[:, 2] = 2
        r1, f1 = features(z, 255 - frames, x, 255 - y)
        np.testing.assert_array_equal(r, r1)
        self.assertFalse(np.array_equal(f, f1))

    def test_quadratic(self):
        g = np.random.default_rng(52)
        mu = g.normal(size=(100, 2))
        nu = g.random((100, 2))
        nu[::18] = 0
        score = surrogate(mu, nu)
        choices = select(score, "grid")
        for n, j in enumerate(choices):

            def single(p, i, n=n):
                w = p / 8
                return (2 * mu[n, i] * w - nu[n, i] * w * w) / 8 - (p > 0) / 128

            best = tuple(max(range(9), key=lambda k, i=d: single(k, i)) for d in (0, 1))
            self.assertEqual(MENU[j], best)
        tie = np.zeros((10, len(MENU)))
        self.assertEqual(select(tie, "grid").sum(), 0)

    def test_weights_information(self):
        g = np.random.default_rng(54)
        idx = np.repeat(np.arange(1, 7), np.arange(1, 7))
        w = sample_weights(idx)
        for j in np.unique(idx):
            self.assertAlmostEqual(w[idx == j].sum(), 1 / 6)
        n = len(idx)
        tr = {
            "r": g.random((n, 3)),
            "f": g.random((n, 8)),
            "mu": g.random((n, 2)),
            "nu": g.random((n, 2)),
            "risk": g.random((n, len(MENU))),
            "actor": idx,
            "first": 2 * (idx % 2),
        }
        for spec in SPECS:
            rule = train(tr, spec, 1.0)
            out = execute(rule, tr)
            self.assertFalse(out[tr["first"] == 0].any())
            if spec[1] == "r":
                blinded = {k: tr[k] for k in ("r", "first")}
                np.testing.assert_array_equal(out, execute(rule, blinded))
                with self.assertRaises(ValueError):
                    rule(tr["r"], tr["nu"])
            if spec[2] == "corners":
                self.assertTrue(all(k in (0, 8) for j in out for k in MENU[j]))
        self.assertEqual(EDITS[FULL], 2)


if __name__ == "__main__":
    unittest.main()
