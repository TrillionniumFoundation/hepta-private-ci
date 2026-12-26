from hashlib import sha256
from statistics import mean
from unittest import TestCase

from .report import HERE,TRANSFER,read
from .study import BUDGETS,CONTROLS,DRAWS,SEED


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results.json")
        cls.cases = cls.data["panels"]

    def test_source(self):
        self.assertEqual(self.data["source"],read("source.json"))
        for path,digest in self.data["source"].items():
            self.assertEqual(sha256((HERE/path).read_bytes()).hexdigest(),digest)
        self.assertEqual((self.data["seed"],self.data["draws"]),(SEED,DRAWS))
        self.assertEqual(len(self.cases),12)
        for teacher in ("gpt","o4"):
            target = self.cases[teacher+"_first_8"]["split"]
            for route in ("first","last"):
                for n in BUDGETS:
                    m = self.cases[f"{teacher}_{route}_{n}"]["split"]
                    for k in ("rows","tasks","calls"):
                        self.assertEqual(m["evaluation"][k],target["evaluation"][k])
                    self.assertEqual(m["evaluation"]["eligible_tasks"],50)
                    self.assertEqual(m["support"],n)
                    self.assertEqual(len(m["owner"]),8)
                    self.assertTrue(all(0<v<=n//8*32 for v in m["owner"]))
                    self.assertEqual(m["used"],sum(m["owner"]))
                    self.assertLessEqual(m["used"],m["available"])

    def test_account(self):
        for panel in self.cases.values():
            ledger = panel["ledger"]
            for k in ("shift","task","flipped","event"):
                self.assertEqual(ledger[k],dict(upload=196,returned=196,ack=147))
            self.assertEqual(ledger["affine"],dict(upload=364,returned=252,ack=147))
            self.assertEqual(sum(ledger["preload"].values()),18263)
            cold = panel["plain"]
            for k,n in (("history",17),("full",321)):
                self.assertEqual(ledger[k],dict(upload=cold["credit"],returned=7*(20+8*n),ack=147))
            if cold["status"]=="complete":
                self.assertTrue(0<cold["paid"]==sum(cold["ledger"].values())<=cold["credit"])
                self.assertIn("plain",panel["scores"])
            else:
                self.assertEqual(cold["paid"],0)
                self.assertNotIn("plain",panel["scores"])

    def test_metrics(self):
        success = True
        for path in self.cases.values():
            scores = path["scores"]
            self.assertEqual(scores["constant"]["brier"],.25)
            self.assertEqual(len(path["detail"]),12)
            for key in TRANSFER:
                for m in ("hit","calls","brier"):
                    target = mean(t[key][m] for t in path["detail"].values())
                    self.assertEqual(scores[key][m],target)
            for record in path["training"].values():
                loss = record["losses"]
                self.assertLessEqual(loss["affine"],min(loss["task"],loss["shift"])+1e-7)
                self.assertTrue(0<=record["slope"]<=1)
            for k in CONTROLS:
                t = path["contrasts"][k]
                self.assertAlmostEqual(t["delta"],scores["shift"]["brier"]-scores[k]["brier"],places=13)
                self.assertTrue(t["interval"][0]<=t["interval"][1])
                self.assertLessEqual(t["wins"]+t["losses"],50)
                success &= t["interval"][1]<0
        self.assertEqual(success,self.data["success"])

    def test_clock(self):
        for name in ("timing.json","timing_repeat.json"):
            c = read(name)
            self.assertEqual(self.cases.keys(),c["panels"].keys())
            for p in c["panels"].values():
                self.assertEqual(len(p["details"]),5+12*5)
                self.assertTrue(all(0<x<=y for z in p["details"].values()
                                     for x,y in zip(z,p["fit"],strict=True)))
