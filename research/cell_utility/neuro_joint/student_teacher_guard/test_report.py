from fractions import Fraction as F
from hashlib import sha256
import json
from unittest import TestCase

from . import evaluate as e


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((e.t.HERE/"selection.json").read_bytes())
        cls.output = json.loads((e.t.HERE/"results.json").read_bytes())

    def test_artifacts(self):
        self.assertEqual(self.lock["files"],e.t.identity())
        self.assertEqual(self.lock["seed"],sha256((e.t.HERE/"seed.txt").read_bytes()).hexdigest())
        self.assertEqual(self.output["training"],sha256((e.t.HERE/"selection.json").read_bytes()).hexdigest())
        self.assertEqual(self.output["verification"]["verified"],58)
        self.assertEqual(self.lock["limits"],{str(k):e.p.limits(k) for k in (1,16)})

    def test_counts_and_accounting(self):
        digests = set()
        for mode,n in e.panel.COUNTS.items():
            sessions = self.lock["choices"][mode]
            self.assertEqual(len(sessions),n)
            digests.update(session["training"] for session in sessions)
            ours = self.output["results"][mode]
            for drift,sheet in ours.items():
                self.assertEqual(len(sheet["methods"]),21)
                for name,row in sheet["methods"].items():
                    self.assertEqual(F(row["net"]),F(sheet["controls"]["base"])+F(row["owners"]["average"]))
                    self.assertEqual(row["groups"]["average"],row["panels"]["average"])
                    self.assertEqual(row["groups"]["average"],row["owners"]["average"])
                    k = n*48 if name.startswith("local/") else n*3
                    for layer,count in [("owners",n*48),("groups",k),("panels",n)]:
                        self.assertEqual(sum(row[layer][field] for field in ("better","worse","equal")),count)
                    for horizon in (2048,65536):
                        self.assertEqual(F(row["vs_always_zero"][str(horizon)]),
                                         F(sheet["initial"])+F(row["owners"]["average"])*horizon)
        self.assertEqual(len(digests),sum(e.panel.COUNTS.values()))

    def test_extreme_drift(self):
        for mode,sheets in self.output["results"].items():
            end = sheets["1"]
            for name,row in end["methods"].items():
                if name.split("/")[1] not in ("guard","drift","pair","unstructured","raw_cue"):
                    continue
                self.assertEqual(row["groups"]["worse"],row["switched"])
                if row["switched"]:
                    self.assertEqual(F(row["owners"]["worst"]),-F(47,2400))

    def test_primary(self):
        a,b = [self.output["results"][name]["0"] for name in (e.panel.STANDARD,e.panel.VARIED)]
        def gain(row):
            main = F(row["methods"]["sorted/guard"]["net"])
            return main>F(row["controls"]["base"]) and main>F(row["methods"]["sorted/family"]["net"])
        self.assertEqual(self.output["passed"],gain(a) and gain(b) and
                         min(map(F,a["methods"]["sorted/guard"]["by_condition"].values()))>=0)
