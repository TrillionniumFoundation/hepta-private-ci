import json
import unittest
from fractions import Fraction as F
from .run import HERE,lock
from .decide import RULES


class Results(unittest.TestCase):
    def test_scores(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_guard/results.json").read_bytes())["evaluation"]
        self.assertEqual(ev["audit"],old["audit"])
        checks = 0
        for selected,ref in (("full","all"),("0","unseen0"),("1","unseen1")):
            prices = ev["panels"][ref]
            calls = obj["choice"]["calls"][selected]
            self.assertEqual(sum(v["common"]["tasks"] for k,v in prices.items() if k.endswith("+0")),calls["details"])
            self.assertEqual(sum(v["common"]["first"] for k,v in prices.items() if k.endswith("+0")),calls["first"])
            self.assertEqual(sum(c["buy"] for v in prices.values() for c in v["policies"].values()),calls["second"])
            checks += 2*sum(v["common"].get("chances",0) for v in prices.values())
        self.assertEqual(checks,obj["choice"]["native_cases"])
        for tag,group in ev["panels"].items():
            for key,v in group.items():
                p,x = key.split("+")
                before = old["panels"][tag]["prices"][p]["one"]
                a,r = v["common"],v["policies"]
                self.assertEqual(set(r),set(RULES))
                for k,j in (("tasks","tasks"),("base","gain"),("first","calls"),("hits","hits")):
                    self.assertEqual(a[k],before[j])
                self.assertEqual(r["stop"]["buy"],0)
                self.assertEqual(r["stop"]["total"],a["base"])
                self.assertEqual(r["path"]["multi"],0)
                self.assertLessEqual(r["grid"]["buy"],r["gate"]["buy"])
                for name,c in r.items():
                    self.assertLessEqual(c["multi"],c["buy"])
                    self.assertLessEqual(c["buy"],a.get("chances",0))
                    self.assertEqual(c["fee"],c["buy"]*(F(p)+F(x))*10**12)
                    self.assertLessEqual(c["losses"],c["possible"])
                    self.assertLessEqual(abs(c["total"]-a["base"]-c["expected"]),1)
                    if name!="model":
                        self.assertGreaterEqual(c["expected"],c["floor"])
                        self.assertGreaterEqual(c["floor"],0)
                        self.assertEqual(c["neg"],0)
                        self.assertLessEqual(c["possible"],c["multi"])
