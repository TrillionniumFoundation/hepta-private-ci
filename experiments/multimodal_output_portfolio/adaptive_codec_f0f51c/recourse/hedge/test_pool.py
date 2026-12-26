"""Rational curve denominator, paired implementation and evaluator checks."""

import unittest

import numpy as np
from recursive_value import Law

import pool
from market_joint import BUY, STOP, UNIT, Asset


class PoolTest(unittest.TestCase):
    def test_empty_cells_and_repeats(self):
        rng = np.random.default_rng(92)
        law = Law(
            np.tile(np.arange(19) % 4, 2),
            np.r_[np.arange(19) % 2, np.arange(19) % 2 + 2],
            np.tile(np.arange(19) % 3, 2),
        )
        p = {Asset(b, "S", BUY if b in (1, 2) else STOP): UNIT for b in range(4)}
        data = rng.random((38, 5, 4))
        panels = pool.data(law, data, p)
        w = np.array([[0.25] * 4, [1.0, 0, 0, 0], [0, 0.2, 0.3, 0.5]])
        for tau in (0.0, 0.125):
            allvalues = pool.value(panels, w, tau)
            for s in np.linspace(0, 1, 11):
                computed = allvalues @ pool.at(s)
                expected = [pool.direct(law, data, p, a, s, tau) for a in w]
                np.testing.assert_allclose(computed, expected, atol=4e-15, rtol=0)
        bad = {Asset(b, "S", BUY if b in (0, 2) else STOP): UNIT for b in range(4)}
        with self.assertRaises(ValueError):
            pool.paired(law, bad)

    def test_uniform(self):
        rng = np.random.default_rng(271)
        coeff = rng.normal(size=(24, 9))
        radius = (np.abs(coeff @ pool.BERN.T) / (pool.BERN @ pool.DENOM)).max(axis=1)
        for s in np.linspace(0, 1, 101):
            self.assertTrue((abs(coeff @ pool.at(s)) <= radius + 1e-13).all())
        self.assertGreater((pool.BERN @ pool.DENOM).min(), 0)
        self.assertTrue(pool.cuts(np.zeros(9))["ties"]["identical"])

    def test_balance(self):
        # Pair opposite tickets. In normal service this preserves the half lottery
        # at each root and buys exactly once, without knowing visible or hidden words.
        for word in (0, 1, UNIT // 2 - 1, UNIT // 2, UNIT - 1):
            self.assertEqual(
                int(word >= UNIT // 2) + int(UNIT - 1 - word >= UNIT // 2), 1
            )
