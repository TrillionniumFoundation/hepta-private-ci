"""Witnesses for two resource prices, degenerate margins and non-regression."""

import unittest

import numpy as np
from policy_tree import MENU

from certified import Auditor
from market_joint import ARMS, BUY, STOP, UNIT, Asset, Book
from premium import certificate


def case(alternate=0, fallback=0.11):
    table = np.full((4, 4, len(MENU)), 0.08)
    table[:, :, 0] = 0.12
    table[:, :, 5] = np.array([0.174, 0.167, 0.121, 0.121])[:, None]
    other = table.copy()
    other[:, :, 0] = fallback
    if alternate is not None:
        other[alternate, :, 5] = 0.22
    book = Book(np.ones((4, 4)), {k: table if k == "S" else other for k in ARMS})
    plan = {Asset(b, "S", BUY if b < 2 else STOP): UNIT for b in range(4)}
    return Auditor(book), plan


class TestPremium(unittest.TestCase):
    def test_exchange(self):
        for changed, count in ((0, 1), (2, 2)):
            report = certificate(*case(changed))
            self.assertEqual(len(report["witness"]), count)
            self.assertGreater(report["rho"], 0.0)
            self.assertGreater(report["path"][-1]["ratio"], 0.0)
            self.assertLessEqual(report["path"][-1]["ratio"], report["rho"])
            self.assertAlmostEqual(report["path"][-1]["ratio"], report["rho"], places=5)
            self.assertTrue(report["path"][-1]["strict_decrease"])

    def test_flat(self):
        result = certificate(*case(None))
        self.assertEqual(result["rho"], 0.0)
        self.assertTrue(
            all(x["ordinary_increment"] == 0.0 for x in result.get("path", []))
        )

    def test_withhold_claim(self):
        for early in (0.12, 0.13):
            with self.assertRaises(ArithmeticError):
                certificate(*case(2, early))
        aud, plan = case(2)
        with self.assertRaises(ValueError):
            certificate(aud, {a: UNIT // 2 for a in plan})
