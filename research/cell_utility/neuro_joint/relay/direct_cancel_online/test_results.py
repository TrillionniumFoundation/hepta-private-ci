import json
from unittest import TestCase
from .run import HERE,lock
from .replay import ORDERS,RATES


class Test(TestCase):
    def test_metrics(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_reduce/results.json").read_bytes())
        self.assertEqual(ev["audit"],{k:old["evaluation"]["audit"][k] for k in ("details","status","0","1","mixed")})
        for panel_key,d in ev["panels"].items():
            ordering,rate,name = panel_key.split("/")
            self.assertIn(rate,RATES)
            self.assertIn(ordering,ORDERS)
            arm = d["metrics"]
            ref = old["evaluation"]["panels"][name]["metrics"]
            for label,oldlabel in (("local","raw/0"),("dense","raw/1")):
                for key in ("loss","macro","hits","false"):
                    self.assertEqual(arm[label][key],ref[oldlabel][key])
            expected = sum((x["tasks"]+3)//4 for x in d["receivers"])
            self.assertEqual(d["labels"],dict(never=0,quarter=expected,all=d["tasks"])[rate])
            self.assertGreaterEqual(d["status"],d["labels"])
            self.assertEqual(d["tasks"],sum(x["tasks"] for x in d["receivers"]))
            for label,fallback in (("ridge_zero","local"),("ridge_half","mid")):
                row = arm[label]["identity"]
                self.assertLessEqual(row["observed"],row["bound"])
                self.assertLessEqual(row["shift"],0)
                self.assertLessEqual(abs(row["regret"]-row["observed"]-row["shift"]-row["missing"]),2)
                if rate=="all":
                    self.assertEqual(row["missing"],0)
                    self.assertEqual(row["shift"],0)
                if rate=="never":
                    self.assertEqual(row["observed"],0)
                    self.assertEqual(arm[label]["loss"],arm[fallback]["loss"])
            for label in ("local","dense","mid"):
                self.assertGreaterEqual(arm[label]["loss"],d["oracle"])
