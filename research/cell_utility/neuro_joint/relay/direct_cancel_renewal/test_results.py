import json
from fractions import Fraction as F
from unittest import TestCase
from .run import HERE,lock
from .optimize import GOAL


class Tests(TestCase):
    def test_counts(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_prefix/results.json").read_bytes())
        self.assertEqual(old["choice"]["prior"],obj["choice"]["prior"])
        self.assertEqual(ev["audit"],old["evaluation"]["audit"])
        for name,prices in ev["panels"].items():
            for p,table in prices.items():
                row,control = table["renewal"],old["evaluation"]["panels"][name][p]
                baseline = control["policies"]["rebid"]
                self.assertTrue(baseline["floor"]<=row["floor"]<=row["ceiling"]<=control["adaptive_upper"])
                self.assertGreaterEqual(row["expected"],row["floor"])
                self.assertGreaterEqual(row["buy"],baseline["buy"])
                self.assertLessEqual(row["actual"],row["reserved"])
                self.assertLessEqual(row["losses"],row["possible"])
                self.assertEqual(row["uses_random_stop"],0)
        for k,name in (("full","all"),("0","unseen0"),("1","unseen1")):
            rates = obj["choice"]["bounds"][k]
            calls = obj["choice"]["calls"][k]
            prices = ev["panels"][name]
            self.assertEqual(sum(v["renewal"]["tasks"] for v in prices.values()),calls["details"])
            self.assertEqual(sum(v["renewal"]["actual"] for v in prices.values()),calls["queries"])
            self.assertEqual(bool(rates["outside"]),F(rates["max_gap"])>GOAL)
            for p,row in rates["prices"].items():
                now = prices[p]["renewal"]
                oldp = old["evaluation"]["panels"][name][p]["policies"]["rebid"]
                self.assertEqual(now["buy"],row["buy"])
                self.assertEqual(now["buy"]-oldp["buy"],row["new_buys"])
                self.assertEqual(oldp["floor"],row["nested"])
                self.assertLessEqual(abs(now["floor"]-row["nested"]-row["lift"]),1)
