"""Validate denominators, locked inputs, paired directions, and decision gates."""
from fractions import Fraction
from itertools import product
import json
import unittest

from .fit import ARMS, HERE, program
from .wire import traffic


class TestResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((HERE/"training.json").read_text())
        cls.report = json.loads((HERE/"results.json").read_text())

    def test_program_and_coverage(self):
        self.assertEqual(self.lock["program"], program())
        self.assertEqual(self.lock["weights"], self.report["weights"])
        self.assertLess(self.lock["diagnostics"]["max_distributed_error"], 1e-9)
        self.assertLess(self.report["original_two_neighbor_error"], 1e-12)
        for name, meta in self.lock["panels"].items():
            rows = self.report["panels"][name]
            self.assertEqual(sum(meta["sizes"]), rows["dialogues"])
            self.assertEqual(16 * rows["sources"], meta["train"])
            self.assertEqual(sum(meta[k] for k in ("seen_service", "repeated", "absent", "train", "held")),
                             meta["raw"])
            self.assertNotIn("identity", rows["metrics"])
        for k, v in self.lock["wire"].items():
            self.assertEqual(traffic(int(k)), v)

    def test_integrity(self):
        tables = self.report["panels"]
        for name, rows in tables.items():
            metrics = rows["metrics"]
            n = rows["sources"]
            self.assertTrue(set(ARMS) <= set(metrics))
            self.assertEqual("identity" in metrics, name == "original")
            for k, row in metrics.items():
                self.assertTrue(0 < row["brier"] <= row["worst_source"] <= 1)
                if k == "hierarchy":
                    continue
                result = row["versus"]
                gain = row["brier"] - metrics["hierarchy"]["brier"]
                self.assertAlmostEqual(result["gain"], gain)
                values = result["by_source"]
                self.assertEqual(n, len(values))
                self.assertEqual(sum(x > 0 for x in values), result["wins"])
                self.assertAlmostEqual(sum(values)/n, gain)
                self.assertEqual(result["passed"], gain >= .001 and result["wins"] > n/2
                                 and result["lower_0125"] > 0)
        shared = all(tables["original"]["metrics"][k]["versus"]["passed"]
                     for k in ("shuffled", "no_group"))
        transfer = all(tables[k]["metrics"]["no_group"]["versus"]["passed"]
                       for k in ("test", "dev"))
        self.assertEqual(self.report["gates"], dict(shared=shared, transfer=transfer))

    def test_scalar_condition_exact(self):
        # Four independent unit-variance noises. The first two are also in the global average.
        for bias, local, step in product((0, 1, 3), (0, 1, -2), (Fraction(1, 5), Fraction(3, 4))):
            direct = 0
            for draws in product((-1, 1), repeat=4):
                pooled = bias + Fraction(sum(draws), 4)
                group = local + Fraction(sum(draws[:2]), 2)
                mixed = pooled + step*(group-pooled)
                direct += mixed**2 - pooled**2
            analytic = (2*step*bias*(local-bias)
                        + step**2*((local-bias)**2 + Fraction(1, 4)))
            self.assertEqual(direct/16, analytic)
            if local == 0:
                self.assertEqual(analytic < 0, bias**2 > step/(2-step)/4)
