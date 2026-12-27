from fractions import Fraction as F
from .run import HERE,lock
from .solve import METHODS
import unittest,json


class TestResults(unittest.TestCase):
    def test_data(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        earlier = json.loads((HERE.parent/"direct_cancel_value/results.json").read_bytes())["evaluation"]
        self.assertEqual(ev["audit"],earlier["audit"])
        for selected,ref in (("full","all"),("0","unseen0"),("1","unseen1")):
            rows = [v for arms in ev["panels"][ref]["prices"].values() for v in arms.values()]
            self.assertEqual(sum(v["tasks"] for v in rows),obj["choice"]["calls"][selected]["details"])
            self.assertEqual(sum(v["calls"] for v in rows),obj["choice"]["calls"][selected]["queries"])
        for tag,group in ev["panels"].items():
            old = earlier["panels"][tag]
            self.assertEqual(group["accounts"],old["accounts"])
            for p,rows in group["prices"].items():
                self.assertEqual(set(rows),set(METHODS))
                one = old["policies"]["value@"+p]
                self.assertEqual(rows["one"]["calls"],one["reads"])
                self.assertEqual(rows["one"]["net"],one["prices"][p]["net"])
                self.assertEqual(rows["none"]["raw"],old["policies"]["none"]["raw"])
                for name,x in rows.items():
                    self.assertEqual(x["tasks"],old["tasks"])
                    self.assertEqual(x["calls"],x["initial"]+x["followup"])
                    self.assertTrue(0<=x["followup"]<=x["initial"]<=x["tasks"])
                    self.assertTrue(0<=x["reached"]<=x["branch"]<=x["tasks"])
                    self.assertTrue(x["changed_second"]<=x["different_path"]<=x["tasks"])
                    self.assertTrue(x["strict"]<=x["tasks"])
                    self.assertLessEqual(x["expected"],rows["adaptive"]["expected"])
                    for v in x["paired"].values():
                        self.assertEqual(sum(v),group["accounts"])
                    self.assertLessEqual(abs(x["net"]-x["raw"]-F(p)*10**12*x["calls"]/x["tasks"]),1)
                    if name not in ("adaptive","greedy"):
                        self.assertEqual(x["strict"],0)
