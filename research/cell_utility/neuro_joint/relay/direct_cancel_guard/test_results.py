from fractions import Fraction as F
from .run import HERE,lock
from .guard import RULES
import unittest,json


class TestResults(unittest.TestCase):
    def test_records(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_tail/results.json").read_bytes())["evaluation"]
        self.assertEqual(ev["audit"],old["audit"])
        for selected,ref in (("full","all"),("0","unseen0"),("1","unseen1")):
            rows = [v for arms in ev["panels"][ref]["prices"].values() for v in arms.values()]
            self.assertEqual(sum(v["tasks"] for v in rows),obj["choice"]["calls"][selected]["details"])
            self.assertEqual(sum(v["calls"] for v in rows),obj["choice"]["calls"][selected]["queries"])
        for tag,group in ev["panels"].items():
            self.assertEqual(group["accounts"],old["panels"][tag]["accounts"])
            for p,rows in group["prices"].items():
                self.assertEqual(set(rows),set(RULES))
                for rule in ("one","adaptive","none"):
                    for k in ("tasks","hits","net","raw","calls","false_confirm"):
                        self.assertEqual(rows[rule][k],old["panels"][tag]["prices"][p][rule][k])
                self.assertEqual(rows["safe"]["reserved"],rows["short"]["reserved"])
                self.assertLessEqual(rows["short"]["calls"],rows["safe"]["calls"])
                self.assertEqual(rows["project"]["calls"],rows["one"]["calls"])
                self.assertEqual(rows["full"]["exact"],rows["full"]["tasks"])
                for rule,r in rows.items():
                    self.assertEqual(sum(r["accounts"]),group["accounts"])
                    self.assertEqual(r["accepted"],r["partial"]+r["exact"])
                    self.assertTrue(r["calls"]<=r["reserved"])
                    self.assertLessEqual(r["improved"]+r["lost"],r["tasks"])
                    self.assertLessEqual(abs(r["gain"]-rows["none"]["raw"]+r["net"]),1)
                    self.assertLessEqual(abs(r["net"]-r["raw"]-F(p)*10**12*r["calls"]/r["tasks"]),1)
                    if rule in ("none","safe","short","safe1","safe2"):
                        self.assertEqual(r["lost"]+r["accounts"][2]+r["negative_bound"],0)
                        self.assertGreaterEqual(r["worst"],0)
                        self.assertGreaterEqual(r["gain"],r["guarantee"])
