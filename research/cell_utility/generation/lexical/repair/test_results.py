"""Audit published counts without re-reading any trajectories or individual tasks."""
import json
import unittest

from .simulator import HERE


class Audit(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE/"results.json").read_text())

    def verify_cost(self,row):
        n = row["total"]
        self.assertEqual(row["calls"],row["diagnostics"]+row["requests"]+row["checks"])
        self.assertAlmostEqual(row["mean_calls"],row["calls"]/n)
        self.assertAlmostEqual(row["rate"],row["passed"]/n)
        self.assertLessEqual(row["worsened"],min(row["harm"],n))
        self.assertLessEqual(row["dropped"],n)
        self.assertLessEqual(row["passed"],n)

    def verify_pair(self,p,a,b):
        self.assertEqual(sum(p.values()),a["total"])
        self.assertEqual(p["both"]+p["first_only"],a["passed"])
        self.assertEqual(p["both"]+p["second_only"],b["passed"])

    def test_strata(self):
        panels = self.data["main"]
        for name,n in (("all",161),("four",69),("many",92)):
            panel = panels[name]
            models = panel["models"]
            for key,row in models.items():
                self.verify_cost(row)
                self.assertEqual(row["total"],n)
                self.assertEqual(row["checks"],n)
                self.assertEqual(row["diagnostics"],0 if key in ("fixed","none","all") else n*5)
                self.assertEqual(row["dropped"],0)
                if name=="all":
                    for item in ("passed","harm","calls","requests","worsened"):
                        self.assertEqual(row[item],sum(panels[k]["models"][key][item] for k in ("four","many")))
            for key,p in panel["net_vs"].items():
                self.verify_pair(p,models["net"],models[key])
            for cap,comparisons in panel["both_vs"].items():
                for key,p in comparisons.items():
                    self.verify_pair(p,models["both"+cap],models[key+cap])

    def test_caps_and_failures(self):
        for name,curve in self.data["curves"].items():
            self.assertEqual(set(curve),{str(t) for t in range(6,16)})
            self.assertEqual(curve["15"],self.data["main"]["all"]["models"][name])
            for cap,row in curve.items():
                self.verify_cost(row)
                self.assertLessEqual(row["calls"],int(cap)*row["total"])
            stress = self.data["drop_first"][name]
            a,b = stress["once"],stress["twice"]
            self.verify_cost(a)
            self.verify_cost(b)
            self.assertEqual(a["checks"],a["total"])
            self.assertEqual(b["checks"],2*a["total"]-a["passed"])
            self.assertEqual(stress["gain"],b["passed"]-a["passed"])
            self.assertEqual(stress["extra"],b["calls"]-a["calls"])
            self.verify_pair(stress["twice_vs_once"],b,a)
            self.assertEqual(stress["twice_vs_once"]["second_only"],0)
            self.assertLessEqual(b["calls"],30*b["total"])
