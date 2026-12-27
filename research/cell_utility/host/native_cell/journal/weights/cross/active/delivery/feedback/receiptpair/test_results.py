import json
from pathlib import Path
import unittest

from .audit import ARMS, CASES, saved, summarize


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.old = saved()
        report = json.loads(Path(__file__).with_name("audit.json").read_text())
        cls.analysis, cls.design = report["analysis"], report["geometry"]

    def test_reconstruct(self):
        self.assertEqual(self.analysis, summarize(self.data, self.old, self.design))
        for group in self.analysis.values():
            for k in ARMS:
                self.assertEqual(group["routes"][k]["errors"], 2669)
                self.assertEqual(group["routes"][k]["learned"], {"A": 0, "P": 0, "X": 84, "R": 495}[k])
                b = group["bills"][k]
                self.assertEqual(b["all"], b["cold"]+b["minimal"]+b["full"]+b["probes"])

    def test_joint_grants(self):
        for case in CASES:
            single, group = (self.analysis[case+"_"+k] for k in ("one", "group"))
            self.assertEqual(single["routes"], group["routes"])
            self.assertEqual(single["bills"]["R"]["eligibility"], 720)
            self.assertEqual(group["bills"]["R"]["eligibility"], 240)
            self.assertEqual(single["bills"]["X"]["eligibility"], group["bills"]["X"]["eligibility"])
            for k in ARMS:
                self.assertEqual(single["bills"][k]["live"], group["bills"][k]["live"])
                self.assertLess(group["bills"][k]["cold"], single["bills"][k]["cold"])

    def test_price(self):
        for k, result in self.analysis.items():
            bills = result["bills"]
            self.assertEqual(bills["A"]["minimal"], bills["R"]["minimal"])
            self.assertEqual(bills["A"]["minimal"], bills["P"]["minimal"])
            self.assertEqual(bills["X"]["minimal"]-bills["R"]["minimal"], 411+6*4)
            first = 7 if k.startswith("K") else 12
            self.assertEqual(min(bills[z]["hot"] for z in "AP")-bills["R"]["hot"], first)
            self.assertEqual(result["payback"]["live"]["gain"], 7 if k.startswith("K") else 11)
            self.assertEqual(result["payback"]["live_full"]["gain"], 14 if k.startswith("K") else 23)
            for price in result["payback"].values():
                self.assertLess(price["cold_gain"], 0)
                threshold = price["batches_for_profit"]
                self.assertTrue((threshold-1)*price["gain"] <= price["eligibility"] < threshold*price["gain"])
