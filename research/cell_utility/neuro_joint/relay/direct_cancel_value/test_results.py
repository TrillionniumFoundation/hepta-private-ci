import json,unittest
from fractions import Fraction as F
from .run import HERE,lock
from .value import RULES,FIXED,PRICES


class TestResults(unittest.TestCase):
    def test_counts(self):
        obj = json.loads((HERE/"results.json").read_bytes())
        ev = obj.pop("evaluation")
        self.assertEqual(obj,json.loads((HERE/"selection.json").read_bytes()))
        choice = obj.pop("choice")
        self.assertEqual(obj,json.loads((HERE/"fit.json").read_bytes()))
        self.assertEqual(obj["source"],lock())
        tabs = obj["training"]["tables"]
        for key in ("labels","numbers"):
            self.assertEqual(tabs["0"][key]+tabs["1"][key],tabs["full"][key])
        panels = ev["panels"]
        self.assertEqual(panels["all"]["tasks"],688)
        self.assertEqual(ev["audit"]["details"],688)
        self.assertEqual(ev["audit"]["status"],1683)
        self.assertEqual(panels["unseen"]["tasks"],panels["matched"]["tasks"])
        self.assertEqual(panels["unseen"]["tasks"]+ev["audit"]["mixed"],688)
        for key,dst in (("full","all"),("0","unseen0"),("1","unseen1")):
            v = panels[dst]
            self.assertEqual(choice["calls"][key]["details"],v["tasks"]*len(RULES))
            self.assertEqual(choice["calls"][key]["queries"],sum(t["reads"] for t in v["policies"].values()))
        for name,v in panels.items():
            n,p = v["tasks"],v["policies"]
            self.assertEqual(set(p),set(RULES))
            for k,row in p.items():
                self.assertTrue(0<=row["reads"]<=n)
                self.assertTrue(0<=row["hits"]<=n-row["false_confirm"])
                if k in FIXED:
                    self.assertEqual(row["reads"],n*int("none" not in k))
                before = p["period_none" if k.startswith("period") else "none"]["raw"]
                self.assertLessEqual(abs(before-row["raw"]-row["gain"]),1)
                for price,data in row["prices"].items():
                    value = F(price)*row["reads"]*10**12/n
                    self.assertLessEqual(abs(data["net"]-row["raw"]-value),1)
                    for seq in data["paired"].values():
                        self.assertEqual(sum(seq),v["accounts"])
            for k in ("early","value"):
                reads = [p[k+"@"+price]["reads"] for price in PRICES]
                self.assertEqual(reads,sorted(reads,reverse=True))
