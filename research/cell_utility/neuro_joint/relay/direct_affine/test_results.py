from hashlib import sha256
from statistics import mean
from unittest import TestCase

from .guard import ALLOWANCE
from .report import CONTROLS,HERE,TRANSFER,ledger,profile,read
from .study import DRAWS,SEED


class Archive(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("results.json")
        cls.panels = cls.data["panels"]

    def test_source(self):
        self.assertEqual(self.data["source"],read("source.json"))
        for path,digest in self.data["source"].items():
            self.assertEqual(sha256((HERE/path).read_bytes()).hexdigest(),digest)
        self.assertEqual((self.data["seed"],self.data["draws"]),(SEED,DRAWS))
        prior = read("../direct_few/results.json")["panels"]
        self.assertEqual(set(prior),set(self.panels))
        for k,c in self.panels.items():
            self.assertEqual(c["split"],prior[k]["split"])
            self.assertEqual(c["ledger"]["plain"],prior[k]["plain"])
            for arm in ("task","frozen","shift","affine","full","plain"):
                for field in ("hit","brier"):
                    self.assertEqual(c["scores"][arm][field],prior[k]["scores"][arm][field])

    def test_risk(self):
        self.assertEqual(self.data["allowance"],float(ALLOWANCE))
        for p in self.panels.values():
            self.assertEqual(len(p["certificates"]),12)
            for item in p["certificates"].values():
                self.assertLessEqual(item["proposal"],item["upper"])
                self.assertLessEqual(item["installed"],item["bound"])
                self.assertLessEqual(item["bound"],float(ALLOWANCE))
                self.assertEqual(item["accepted"],item["upper"]<0.)
                if item["accepted"]:
                    self.assertEqual(item["installed"],item["proposal"])
                else:
                    self.assertEqual(item["slope"],0.)
            self.assertEqual(p["ledger"]["guard"],dict(upload=196,returned=196,ack=147))
            self.assertEqual(ledger(p,"local",False),0)
            self.assertEqual(ledger(p,"guard",False),539)
            self.assertEqual(ledger(p,"guard",True),18802)
            self.assertEqual(ledger(p,"affine",True),19026)

    def test_scores(self):
        success = True
        for p in self.panels.values():
            if not p["split"]["evaluation"]["ignored_episodes"]:
                for row in p["scores"].values():
                    self.assertEqual(row["brier"],row["clean_brier"])
                    self.assertEqual(row["hit"],row["clean_hit"])
            for arm in TRANSFER:
                for name,v in p["scores"][arm].items():
                    self.assertEqual(v,mean(path[arm][name] for path in p["paths"].values()))
            for arm in CONTROLS:
                c = p["compared"][arm]
                self.assertAlmostEqual(c["delta"],p["scores"]["guard"]["brier"]-p["scores"][arm]["brier"],places=13)
                self.assertLessEqual(c["wins"]+c["losses"],50)
                success &= c["interval"][1]<=1.e-4 if arm=="affine" else c["interval"][1]<0.
        self.assertEqual(success,self.data["success"])

    def test_timing(self):
        for name in ("timing.json","timing_repeat.json"):
            clock = read(name)
            fees,ratios = profile(self.panels,clock)
            self.assertEqual(clock["panels"].keys(),self.panels.keys())
            self.assertTrue(all(t["mean_ms"]>0 for t in fees.values()))
            self.assertLessEqual(ratios["costlier"],144)
            for group in clock["panels"].values():
                for stage in group["steps"].values():
                    self.assertTrue(all(0<x<=y for x,y in zip(stage,group["fit"],strict=True)))
