"""Replay the fixed selection, mixture enclosure, equal-quality and cost checks."""
from fractions import Fraction as F
from pathlib import Path
from unittest import TestCase
import hashlib
import json
from .run import ORDERS,total

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT/name).read_bytes())


class Outcomes(TestCase):
    def test_consistency(self):
        r = read("results.json")
        self.assertEqual(r["training"],hashlib.sha256((ROOT.parent/"training.json").read_bytes()).hexdigest())
        self.assertEqual((r["levels"],r["worlds"],r["threads"],r["unseen"]),(490,256,1,0))
        a = r["records"]
        old = read("../incremental/results.json")
        self.assertEqual(a["A"],a["B"])
        self.assertEqual(a["A"]["word_material"],old["artifacts"]["free"])
        self.assertTrue(a["A"]["word_matched"])
        self.assertEqual(a["C"]["word_material"],a["D"]["word_material"])
        self.assertEqual(a["C"]["first_material"],a["C"]["word_material"])
        self.assertNotEqual(a["A"]["word_material"]["trace"],a["C"]["word_material"]["trace"])
        self.assertLess(r["checks"]["probability_error"],1e-12)
        self.assertLess(r["checks"]["pure_float_error"],1e-13)
        low,high = map(F,r["checks"]["maximum"])
        self.assertGreater(F(r["checks"]["margin_at_least"]),F(2,10000))
        for m in "CD":
            self.assertFalse(a[m]["first_matched"] or a[m]["word_matched"])
            self.assertEqual({v["level"] for v in a[m]["path"].values()},{176})
            scores = [a[m]["path"][str(i)]["score"] for i in (1,4,16,64,256)]
            self.assertEqual(sorted(set(scores)),scores)
            for step,v in r["checks"]["mixtures"][m].items():
                l,h = map(F,v["metrics"]["J"])
                self.assertLess(h-l,F(1,10**18))
                self.assertEqual(list(map(F,v["gap"])),[low-h,high-l])
                self.assertGreater(low-h,F(7,1000))
                self.assertLessEqual(h,F(v["chord_upper"]))
                self.assertAlmostEqual(float(l),a[m]["path"][step]["score"],13)

    def test_balanced_costs(self):
        for name,rev in (("times.json",False),("times_repeat.json",True)):
            logs = read(name)
            self.assertEqual(logs["reverse"],rev)
            orders = tuple(b["order"] for b in logs["blocks"])
            self.assertEqual(orders,tuple(s[::-1] for s in reversed(ORDERS)) if rev else ORDERS)
            for i in range(4):
                self.assertEqual(set(s[i] for s in orders),set("ABCD"))
            for b in logs["blocks"]:
                for method,x in b["clocks"].items():
                    self.assertEqual(x["total"],total(logs["inputs"],x["convert"],x["fit"],x["save"]))
                    if method in "CD":
                        self.assertEqual(x["first_total"],total(logs["inputs"],x["convert"],
                                                                 x["through_first"],x["first_save"]))
