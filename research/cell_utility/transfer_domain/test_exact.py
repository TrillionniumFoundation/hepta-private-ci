from fractions import Fraction
import json
import unittest

from prefix import Q
from .exact import compare, counterexample, exact_scaled
from .freeze import HERE


class ExactAudit(unittest.TestCase):
    def test_exact_ties(self):
        # x'x=4, rhs zero, nonzero prior. The exact update is half the prior.
        self.assertEqual(exact_scaled([[4]],[[0]],[[3]]), [[Fraction(3,2)]])
        for k,b in [(3,2),(-3,-2),(1,0),(-1,0)]:
            report = compare([[4]],[[0]],[[k]],[[b]])
            self.assertTrue(report["matches"])
            self.assertEqual(report["ties"],1)

    def test_dense_and_singular(self):
        self.assertEqual(exact_scaled([[2,2],[2,2]],[[2,2]],[[0,0]]),[[Q//4,Q//4]])
        case = counterexample()
        self.assertTrue(case["box"])
        self.assertFalse(case["matches"])

    def test_reject_drift(self):
        for g in ([[0,0],[1,0]],[[-4,0],[0,0]],[[True,0],[0,0]]):
            with self.assertRaises(ValueError):
                exact_scaled(g,[[0,0]],[[0,0]])

    def test_record(self):
        rows = json.loads((HERE / "exact.json").read_bytes())["checked"]
        self.assertEqual(sum(v["coordinates"] for v in rows.values() if v["matches"]),3120)
        items = json.loads((HERE / "hia_prior.json").read_bytes())["cases"]
        self.assertEqual(sum(s["status"] == 103 for s in items),12)
        self.assertEqual(sum(s["status"] == 0 and s["parent"] and s["residual_box"]
                             for s in items),12)
