from .run import HERE,lock
from .policy import RULES
import unittest,json


class TestResults(unittest.TestCase):
    def test_records(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        old = json.loads((HERE.parent/"direct_cancel_guard/results.json").read_bytes())["evaluation"]
        self.assertEqual(ev["audit"],old["audit"])
        for selected,ref in (("full","all"),("0","unseen0"),("1","unseen1")):
            rows = [v for arms in ev["panels"][ref]["prices"].values() for v in arms.values()]
            self.assertEqual(sum(v["tasks"] for v in rows),obj["choice"]["calls"][selected]["details"])
            self.assertEqual(sum(v["buy"] for v in rows),obj["choice"]["calls"][selected]["queries"])
        for tag,group in ev["panels"].items():
            self.assertEqual(group["accounts"],old["panels"][tag]["accounts"])
            for p,rows in group["prices"].items():
                self.assertEqual(set(rows),set(RULES))
                ref = old["panels"][tag]["prices"][p]["safe1"]
                for k,j in (("hit","hits"),("buy","calls"),("sample","gain"),("expected","gain")):
                    self.assertEqual(rows["path"][k],ref[j])
                self.assertEqual(rows["face"]["buy"],rows["uniform"]["buy"])
                self.assertEqual(rows["face"]["buy"],rows["early"]["buy"])
                self.assertGreaterEqual(rows["face"]["expected"],rows["uniform"]["expected"])
                self.assertGreaterEqual(rows["face"]["sample"],rows["uniform"]["sample"])
                for name,r in rows.items():
                    self.assertEqual(sum(r["sample_accounts"]),group["accounts"])
                    self.assertEqual(sum(r["expected_accounts"]),group["accounts"])
                    self.assertTrue(r["sample_worse"]<=r["possible_loss"]<=r["buy"])
                    self.assertTrue(r["binary"]<=r["multi"]<=r["buy"]<=r["tasks"])
                    if name!="early":
                        self.assertEqual(r["expected_worse"]+r["expected_accounts"][2],0)
                        self.assertGreaterEqual(r["expected"],r["certificate"])
                        self.assertGreaterEqual(r["certificate"],0)
