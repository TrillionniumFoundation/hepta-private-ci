import json
from unittest import TestCase

from .fit import HERE,program
from .scoring import gates,speed


class RecordedAdaptation(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = json.loads((HERE/"frozen.json").read_text())
        cls.r = json.loads((HERE/"results.json").read_text())
        cls.t = json.loads((HERE/"timing.json").read_text())

    def test_identical_deployment(self):
        old = json.loads((HERE.parent/"results.json").read_text())
        self.assertEqual(self.f["program"],program())
        self.assertEqual(self.f["stamp"],self.r["stamp"])
        self.assertEqual(self.r["corpus"],old["corpus"])
        for s,scores in self.r["seeds"].items():
            for trial in scores.values():
                self.assertEqual(trial["baseline"],old["seeds"][s]["scores"]["q8"])

    def test_traffic(self):
        n = sum(g["steps"] for g in self.f["groups"])
        self.assertEqual(n,self.f["inputs"]["parts"]["A"]["steps"])
        baseline = n-self.f["groups"][3]["steps"]
        for key,row in self.f["costs"].items():
            price = 280 if key=="full" else 35
            self.assertEqual(row["pass_bytes"],n*price)
            self.assertEqual(row["replay_bytes"],0 if "stored_bytes" in row else baseline*price)

    def test_decisions(self):
        self.assertEqual(self.r["gates"],gates(self.r["paired"],self.r["withdrawal"]))
        self.assertEqual(self.t["median"],speed(self.t["train"]))
        for stage,pairs in self.r["paired"].items():
            table = self.r["summary"][stage]
            for name,d in pairs.items():
                for k in ("brier","hit"):
                    self.assertAlmostEqual(d[k][0],table["pair"][k]-table[name][k])
