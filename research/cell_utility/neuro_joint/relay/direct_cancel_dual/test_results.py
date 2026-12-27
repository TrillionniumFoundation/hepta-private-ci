import json
import unittest
from fractions import Fraction
from .run import HERE,lock
from .solve import GOAL


class Results(unittest.TestCase):
    def test_comparisons(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_coin/results.json").read_bytes())["evaluation"]
        guard = json.loads((HERE.parent/"direct_cancel_guard/results.json").read_bytes())["evaluation"]
        self.assertEqual(ev["audit"],old["audit"])
        for selected,ref in (("full","all"),("0","unseen0"),("1","unseen1")):
            prices = ev["panels"][ref]["prices"]
            calls = obj["choice"]["calls"][selected]
            summary = obj["choice"]["bounds"][selected]
            self.assertEqual(sum(v["tasks"] for v in prices.values()),calls["details"])
            self.assertEqual(sum(v["buy"] for v in prices.values()),calls["queries"])
            self.assertEqual(summary["counts"]["wider"],len(summary["outside"]))
            self.assertTrue(all(Fraction(v)>GOAL for v in summary["outside"]))
            self.assertEqual(Fraction(summary["max_gap"])>GOAL,bool(summary["outside"]))
            for price,v in prices.items():
                self.assertEqual(summary["n"],v["tasks"])
                self.assertEqual(summary["issued"][price+"/buy"],v["buy"])
                prev = old["panels"][ref]["prices"][price]["face"]
                self.assertEqual(v["buy"]-prev["buy"],summary["issued"][price+"/extra"])
        for tag,group in ev["panels"].items():
            self.assertEqual(group["accounts"],old["panels"][tag]["accounts"])
            for p,r in group["prices"].items():
                face = old["panels"][tag]["prices"][p]["face"]
                path = guard["panels"][tag]["prices"][p]["safe1"]
                self.assertEqual(r["tasks"],face["tasks"])
                self.assertEqual(r["control"],face["certificate"])
                self.assertGreaterEqual(r["control"],path["guarantee"])
                self.assertGreaterEqual(r["floor"],r["control"])
                self.assertGreaterEqual(r["ceiling"],r["floor"])
                self.assertGreaterEqual(r["expected"],r["floor"])
                self.assertEqual(sum(r["sample_accounts"]),group["accounts"])
                self.assertEqual(sum(r["expected_accounts"]),group["accounts"])
                self.assertEqual(r["expected_accounts"][2],0)
                self.assertTrue(r["losses"]<=r["possible_loss"]<=r["multi"]<=r["buy"]<=r["tasks"])
                self.assertEqual(r["buy"]-r["multi"],path["calls"])
