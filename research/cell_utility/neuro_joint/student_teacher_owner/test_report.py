from fractions import Fraction as F
import json
from unittest import TestCase

from . import evaluate as e


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((e.HERE/"results.json").read_bytes())
        cls.table = json.loads((e.HERE/"power.json").read_bytes())

    def test_locked(self):
        self.assertEqual(self.report["files"],e.identity())
        self.assertEqual(self.report["exhaustive"],8)
        self.assertEqual(self.report["law"]["vertices"],81)
        self.assertEqual(self.report["law"]["worlds"],3024)
        self.assertNotEqual(*self.report["law"]["witness"]["labels"])
        self.assertEqual(self.report["passed"],all(all(row.values()) for row in self.report["criteria"].values()))

    def test_powers(self):
        for radius,methods in self.table.items():
            for key,info in methods.items():
                for target,bound in info["minimum"].items():
                    self.assertLess(F(bound["previous"]),F(target))
                    self.assertGreaterEqual(F(bound["at"]),F(target))
                for n,entry in info["grid"].items():
                    self.assertEqual(sum(entry["cutoff"]),int(n))
                    self.assertLessEqual(F(entry["strict"]),F(entry["randomized"]))
                    self.assertLessEqual(F(entry["risk"]),e.p.RISK)

    def test_risk(self):
        for cohorts in self.report["results"].values():
            self.assertEqual(len(cohorts),6)
            for trial,records in cohorts.items():
                self.assertEqual(len(records),6)
                radius,shift = next((r,s) for r in e.p.RADII for s in e.law.RATES if trial==f"{r}/{s}")
                for kind in ("strict","randomized"):
                    needed = records["needed/"+kind]
                    always = records["always/"+kind]
                    self.assertEqual(needed["gain"],always["gain"])
                    self.assertLessEqual(F(needed["fee"]),F(always["fee"]))
                for stats in records.values():
                    self.assertLessEqual(F(stats["group_min"]),F(stats["gain"]))
                    self.assertGreaterEqual(F(stats["group_max"]),F(stats["gain"]))
                    if shift<=radius:
                        self.assertLessEqual(F(stats["max_wrong"]),e.p.RISK)
                        self.assertLessEqual(F(stats["max_any_wrong"]),F(1,20))
