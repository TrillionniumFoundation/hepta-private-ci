"""Check explicit experts against moments and bound every prefix of synthetic sequences."""
import unittest

import numpy as np

from ..online.paths import substitute
from .paths import (ALPHA, ARMS, CURVE, INNER, OUTER, bounds, continuous_gain, curves, forecast,
                    inner, normalizer, observe, replay)
from .scoring import summarize


class TestPaths(unittest.TestCase):
    def test_priors(self):
        self.assertEqual(len(ALPHA), 65)
        self.assertEqual(np.sum(ALPHA == 0), 1)
        self.assertAlmostEqual(INNER.sum(), 1.)
        self.assertEqual(INNER[48], .125)
        np.testing.assert_array_equal(CURVE[[16, 32, 48, 64]], np.arange(4))
        np.testing.assert_array_equal(curves(1), np.ones(4))
        self.assertEqual(curves(65)[2], .5)
        a, logz = normalizer(np.array([[1000., 1000.], [-1000., -1000.]]))
        np.testing.assert_array_equal(a, .5)
        np.testing.assert_allclose(logz, np.array([1000., -1000.])+np.log(2))

    def test_all_discrete_paths(self):
        rng = np.random.default_rng(202)
        h, d = np.zeros((2, 4, 4)), np.zeros((2, 4, 4))
        losses = np.zeros((2, len(ARMS)))
        full = np.zeros((2, 4, 65))
        for t in range(1, 25):
            raw = rng.normal(size=(2, 5, 3))
            y = rng.integers(0, 2, size=3)
            out, weights = forecast(raw, np.array([0., .7]), h, d, losses, t)
            self.assertTrue(((0 <= out) & (out <= 1)).all())
            np.testing.assert_allclose(out[0, 1], out[0, 4])
            np.testing.assert_allclose(out[0, 8], out[0, 11])
            w, _ = normalizer(np.log(INNER)-2*full)
            np.testing.assert_allclose(inner(h, d)[0], w, atol=1e-13)
            for j in range(4):
                f = curves(t)[CURVE]*ALPHA
                cand = out[:, :1]+(out[:, j+1:j+2]-out[:, :1])*f[:, None]
                np.testing.assert_allclose(substitute(cand, w[:, j]), out[:, j+8], atol=1e-13)
                full[:, j] += ((cand-y)**2).mean(axis=-1)
            ex, _ = normalizer(np.log(OUTER)-2*losses[:, 8:12])
            np.testing.assert_allclose(weights[:, 3:], ex)
            np.testing.assert_allclose(substitute(out[:, 8:12], ex), out[:, 12], atol=1e-13)
            losses += ((out-y)**2).mean(axis=-1)
            observe(h, d, out, y, t)
            bounds(h, d, losses)

    def test_continuous_oracle(self):
        h = np.array([0., -.1, .1, .72, 1.3])
        d = np.array([0., .3, .5, .8, .9])
        grid = np.linspace(0., 1., 17)[:, None]
        gains = (2*h*grid-d*grid**2).max(axis=0)
        optimum = continuous_gain(h, d)
        np.testing.assert_allclose(optimum, [0., 0., .02, .648, 1.7])
        self.assertTrue((gains+d/1024 >= optimum-1e-14).all())

    def test_violation_detected(self):
        h = np.zeros((2, 4, 4))
        losses = np.zeros((2, len(ARMS)))
        for j in (8, 12, 13):
            bad = losses.copy()
            bad[0, j] = .001
            with self.assertRaisesRegex(ValueError, "prefix bounds"):
                bounds(h, h.copy(), bad)

    def test_identical_predictions(self):
        rng = np.random.default_rng(203)
        seq = [(rng.random((n, 6)), rng.integers(0, 2, n)) for n in (1, 3, 9, 2)]
        beta = np.tile(rng.normal(size=(2, 1, 6)), (1, 5, 1))
        row = replay(seq, beta, np.eye(6), np.array([0., 1.]), .5)
        np.testing.assert_allclose(row["brier"], row["brier"][0], atol=1e-14)
        np.testing.assert_allclose(row["worst"], 0., atol=1e-12)
        np.testing.assert_allclose(row["last"][3:], OUTER)

    def test_panel_and_additivity(self):
        rng = np.random.default_rng(204)
        seq = [(rng.normal(size=(n, 6)), rng.integers(0, 2, n)) for n in (1, 3, 8, 2)]
        rows = [replay(seq, rng.normal(size=(4, 5, 6)), np.eye(6), np.ones(4), 4.)
                for _ in range(3)]
        roster = [dict(panel="dev", service=i, held=4, related=False) for i in (1, 2, 1)]
        panel = summarize(rows, roster, "absent")
        self.assertEqual(panel["sources"], 2)
        c = panel["comparisons"]
        self.assertAlmostEqual(c["organized_local"]["gain"], sum(c[k]["gain"] for k in
                               ("shared", "cooling", "simple_cool64", "organized_simple")))
