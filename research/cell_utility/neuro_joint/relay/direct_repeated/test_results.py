from fractions import Fraction as F
import json
from unittest import TestCase
from prefix import root,DOMAINS
from .run import HERE,lock
from .study import TEACHERS


class Results(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train,cls.picks,cls.data = [json.loads((HERE/name).read_bytes()) for name in
                                       ("training.json","decisions.json","results.json")]

    def test_locks(self):
        for z in (self.train,self.picks,self.data):
            self.assertEqual(z["source"],lock())
        self.assertEqual(self.picks["prior"],root(self.train))
        self.assertEqual(self.data["prior"],root(self.picks))
        for d in DOMAINS:
            t = self.train["teachers"][d]
            a = self.picks["roster"][d]
            self.assertEqual(t["order"],a["order"])
            self.assertEqual(list(map(F,t["rate"])),[F(v,t["rows"]) for v in t["successes"]])
            panel = self.data["cases"][d]
            self.assertEqual(panel["tasks"],a["tasks"])
            for name,choice in a["policies"].items():
                self.assertEqual(sum(map(F,choice["fourth"])),panel["tasks"])
                self.assertEqual(choice["calls"],panel["tasks"]*4)

    def test_budgets(self):
        for d,block in self.data["cases"].items():
            n = block["tasks"]
            for mode in ("all","fourth"):
                ceiling = F(block["ceiling"]["turn" if mode=="all" else "fourth"])
                leader = F(block["policy"]["leader"][mode]["solved"])
                for name,arms in block["policy"].items():
                    line = arms[mode]
                    delta,sw = F(line["gain"]),F(line["switches"])
                    self.assertEqual(F(line["solved"])-leader,delta)
                    self.assertEqual(F(line["net10"]),delta-sw/10)
                    self.assertGreaterEqual(ceiling,F(line["solved"]))
                    self.assertEqual(sum(line[k] for k in ("positive","ties","negative")),n)
                    if d=="pooled":
                        for k in ("gain","switches","net10","solved"):
                            self.assertEqual(F(line[k]),sum(F(self.data["cases"][dom]["policy"][name][mode][k])
                                                           for dom in DOMAINS))
            p = block["policy"]
            for name in ("primary","ignore","placebo"):
                self.assertEqual(F(p[name]["all"]["solved"])-F(p[name]["fourth"]["solved"]),
                                 F(p["primary"]["all"]["solved"])-F(p["primary"]["fourth"]["solved"]))
            self.assertLessEqual(F(block["ceiling"]["task"]),F(block["ceiling"]["turn"]))

    def test_pairs(self):
        for d,entries in self.data["overlap"].items():
            n = self.data["cases"][d]["tasks"]
            self.assertEqual(set(entries["within"]),set(TEACHERS))
            for kind,factor in (("within",6),("cross",4)):
                for row in entries[kind].values():
                    self.assertEqual(row["all"],n*factor)
                    self.assertLessEqual(row.get("successful_same_tool_names",0),row.get("successful",0))
            self.assertEqual(entries["primary"]["previous_vs_final"]["all"],n*3)
            self.assertEqual(entries["primary"]["same_teacher"]["all"],n)
