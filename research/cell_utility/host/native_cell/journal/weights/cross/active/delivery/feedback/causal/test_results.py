import json
from pathlib import Path
import unittest

from .audit import CHANNELS, PREDICTORS, saved, summary


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = saved()
        cls.report = json.loads(Path(__file__).with_name("audit.json").read_text())

    def test_wire(self):
        report = summary(self.data)
        for field, value in report.items():
            if field == "masks":
                value = list(value)
            self.assertEqual(value, self.report[field])
        self.assertEqual(len(PREDICTORS), 20)
        self.assertEqual(report["charges"]["deliver"]["n"], 9900)
        self.assertEqual(report["charges"]["duplicate_feedback"]["n"], 495)
        self.assertEqual(report["charges"]["feedback"]["B"], 10890)

    def test_gains(self):
        totals = self.report["totals"]
        self.assertEqual(totals["D"]["B"]-totals["full_F"]["B"], 36)
        self.assertEqual(totals["D"]["error"]-totals["full_F"]["error"], 37)
        self.assertEqual(totals["full_F"]["B"]-self.report["bounds"]["full"]["fixed_min"], 12)
        self.assertEqual(self.report["oracle"]["common_min"], 1277)
        self.assertEqual(self.report["oracle"]["fixed"][9], totals["D"]["B"])
        for label in "BIFH":
            self.assertEqual(totals["missing_"+label], totals["deny_"+label])

    def test_bounds(self):
        for path in CHANNELS:
            bound = self.report["bounds"][path]
            # The recorded sums rounded down each of the six expectations to one microbyte.
            allowed = (bound["allowed_mean_micro"]+6)/1e6-bound["admitted_min"]
            full = (bound["mean_micro"]+6)/1e6-bound["fixed_min"]
            limit = 6*5+0.693*bound["squared_ranges"]/8
            self.assertLessEqual(allowed, limit)
            self.assertLessEqual(full, limit+bound["missing_ranges"])
            self.assertEqual(bound["actual_H"], self.report["totals"][path+"_H"]["B"])

    def test_denied_and_retired(self):
        for lane in self.data["services"].values():
            x = lane["groups"]
            for p in "BIFH":
                for field in ("_B", "_bits", "_pad", "_error"):
                    self.assertEqual(x["after"]["revoke_"+p+field], x["after"]["D"+field])
                    self.assertEqual(x["before"]["revoke_"+p+field], x["before"]["full_"+p+field])
            self.assertEqual(lane["timing"]["deny_1"], lane["timing"]["missing_2"])
            for k, v in x["all"].items():
                self.assertEqual(v, x["before"][k]+x["after"][k])
                self.assertEqual(v, sum(x["trial"+str(i)][k] for i in range(2, 5)))
