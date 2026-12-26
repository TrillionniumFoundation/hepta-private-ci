import json
from unittest import TestCase

from .fit import HERE,signature
from .scoring import gates,speed
from .update import ARMS


class CompactRecord(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = json.loads((HERE/"frozen.json").read_text())
        cls.r = json.loads((HERE/"results.json").read_text())
        cls.t = json.loads((HERE/"timing.json").read_text())

    def test_ledger(self):
        self.assertEqual(self.f["program"],signature())
        self.assertEqual(self.f["stamp"],self.r["stamp"])
        for seed,orders in self.f["order"].items():
            self.assertEqual(len(orders),3)
            for plan,cost in zip(orders,self.t["train"][seed],strict=True):
                self.assertEqual(sorted(ARMS),sorted(plan))
                self.assertEqual(set(plan),set(cost))
        self.assertEqual(self.t["median"],speed(self.t["train"]))

    def test_same_task(self):
        old = json.loads((HERE.parent/"results.json").read_text())
        self.assertEqual(self.r["corpus"],old["corpus"])
        for stage,scores in self.r["summary"].items():
            for k,v in (("full","tree"),("baseline","baseline"),("original","pair")):
                self.assertEqual(scores[k],old["summary"][stage][v])
            for name,d in self.r["paired"][stage].items():
                for tag in ("hit","brier"):
                    self.assertAlmostEqual(scores["diagonal"][tag]-scores[name][tag],d[tag][0])
        self.assertEqual(self.r["gates"],gates(self.r["paired"],self.r["checks"]))
