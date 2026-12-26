"""Accounting and paired inference checks from aggregates alone."""
import json
from pathlib import Path
import unittest

from .training import LAYOUTS,CAPS,REPEATS,budget


class Aggregate(unittest.TestCase):
    def setUp(self):
        here = Path(__file__).resolve().parent
        self.lock = json.loads((here/"lock.json").read_text())
        self.study = json.loads((here/"results.json").read_text())

    def test_coverage_and_budget(self):
        n = self.study["audit"]["tasks"]
        self.assertEqual(n,161)
        self.assertEqual(self.lock["actual"],budget(82,46))
        for cap in CAPS:
            self.assertEqual(self.lock["combined"][str(cap)],budget(82,cap))
            for layout in LAYOUTS:
                name = f"{layout}{cap}"
                branch = self.study["methods"][name]
                for key,row in branch.items():
                    self.assertEqual(row["repeats"],1 if key=="network" else REPEATS)
                    self.assertEqual(row["accepted"]["mean"],
                                     row["passed"]["mean"]+row["failed"]["mean"])
                    self.assertLessEqual(row["accepted"]["high"],n)
                    self.assertLessEqual(row["raw"]["high"],n)
                    self.assertGreaterEqual(row["calls"]["low"],5*n)
                    self.assertLessEqual(row["calls"]["high"],15*n)
                pair = self.study["paired"][name]
                for control in ("left","right","average","constant","stump"):
                    result = pair["vs_"+control]
                    self.assertEqual(result["wins"]+result["losses"]+result["ties"],REPEATS)
                    self.assertEqual(result["mean"],branch["merged"]["passed"]["mean"]-
                                     branch[control]["passed"]["mean"])

    def test_directional_averages(self):
        for cap in CAPS:
            def avg(k,m):
                return self.study["methods"][k+str(cap)][m]["passed"]["mean"]
            total = avg("GC","merged")+avg("CG","merged")
            comparisons = self.study["doubled_differences"][str(cap)]
            for base in ("GG","CC","UU","UV"):
                self.assertEqual(comparisons[base]["mean"],total-2*avg(base,"merged"))
            self.assertEqual(comparisons["mean_forecast"]["mean"],
                             total-avg("GC","average")-avg("CG","average"))
