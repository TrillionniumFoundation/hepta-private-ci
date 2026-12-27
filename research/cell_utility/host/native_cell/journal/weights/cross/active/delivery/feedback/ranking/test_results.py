import json
from pathlib import Path
import unittest

from .audit import ARMS, CASES, LEADERS, Leader, saved, summarize


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.old = saved()
        report = json.loads(Path(__file__).with_name("audit.json").read_text())
        cls.analysis, cls.design = report["analysis"], report["geometry"]

    def test_reconcile(self):
        self.assertEqual(self.analysis, summarize(self.data, self.old, self.design))
        self.assertEqual(self.design["summary"]["trials"], 495)
        for result in self.analysis.values():
            for k in ARMS:
                self.assertEqual(result["outcomes"][k]["errors"], 2669)
                self.assertEqual(result["bills"][k]["activate"], 990)
                self.assertEqual(result["outcomes"][k]["learned"],
                                 0 if k in ("A", "P", "D") else 84 if k == "X" else 495)

    def test_room(self):
        for case in CASES:
            scores = self.analysis[case]
            bills = scores["bills"]
            for k in LEADERS:
                stats = scores["regret"][k]
                self.assertLessEqual(stats["regret"], stats["upper"])
                self.assertLessEqual(stats["tie_loss"], stats["regret"])
                for ref in ("A", "P"):
                    self.assertEqual(bills[ref]["hot"]-bills[k]["hot"], stats["room_"+ref]-stats["regret"])
                    self.assertLess(bills[ref]["cold_full"], bills[k]["cold_full"])
                    self.assertLess(bills[ref]["hot_minimal"], bills[k]["hot_minimal"])
                self.assertEqual(stats["paid"], stats["oracle"]+stats["regret"])
            self.assertLess(bills["G"]["hot"], min(bills["A"]["hot"], bills["P"]["hot"]))
            self.assertLess(bills["R"]["hot"], bills["G"]["hot"])
            self.assertGreaterEqual(bills["V"]["hot"], bills["A"]["hot"])

    def test_alternating_ties(self):
        # Unit prices for two experts. Returning to a tie can force one more unit of regret.
        learner = Leader("R")
        for i in range(10):
            prices = [0]*32
            prices[31 if i % 2 == 0 else 11] = 1
            learner.step(prices, i == 0)
        stats = learner.finish()
        self.assertEqual((stats["regret"], stats["tie_loss"], stats["paid"], stats["oracle"]), (5, 5, 10, 5))
