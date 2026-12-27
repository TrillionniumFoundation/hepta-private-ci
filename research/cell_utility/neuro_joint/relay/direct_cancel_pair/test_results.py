import json
import unittest
from fractions import Fraction as F
from .run import HERE,lock
from .solve import GOAL


class Results(unittest.TestCase):
    def test_records(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_dual/results.json").read_bytes())["evaluation"]
        self.assertEqual(ev["audit"],old["audit"])
        for selected,ref in (("full","all"),("0","unseen0"),("1","unseen1")):
            prices = ev["panels"][ref]
            summary = obj["choice"]["bounds"][selected]
            calls = obj["choice"]["calls"][selected]
            self.assertEqual(sum(t["tasks"] for row in prices.values() for t in row.values()),calls["details"])
            self.assertEqual(sum(t["actual"] for row in prices.values() for t in row.values()),calls["queries"])
            self.assertEqual(F(summary["max_gap"])>GOAL,bool(summary["outside"]))
            self.assertEqual(len(summary["outside"]),sum(t for k,t in summary["rates"].items() if k.endswith("/wide")))
        for tag,panel in ev["panels"].items():
            for price,row in panel.items():
                prior = old["panels"][tag]["prices"][price]
                for key in ("tasks","hits","buy","sample","expected","floor","ceiling","losses"):
                    self.assertEqual(row["one"][key],prior[key])
                self.assertEqual(row["one"]["actual"],row["one"]["buy"])
                self.assertEqual(row["two"]["actual"]+row["two"]["early_D"],row["two"]["reserved"])
                for name,s in row.items():
                    self.assertTrue(s["floor"]<=s["ceiling"] and s["floor"]<=s["expected"])
                    self.assertTrue(s["buy"]<=s["actual"]<=s["reserved"]<=2*s["buy"])
                    self.assertTrue(s["buy"]*10**12<=s["calls"]<=s["reserved"]*10**12)
                    self.assertTrue(s["losses"]<=s["possible"]<=s["buy"])
                    self.assertGreaterEqual(row["adaptive"]["floor"],s["floor"])
                    self.assertLessEqual(abs(s["calls"]*F(price)-s["fee"]),1)
