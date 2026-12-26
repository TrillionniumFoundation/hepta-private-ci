import json
from pathlib import Path
import unittest

from .audit import ARMS, CASES, saved, summarize


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.prior = saved()
        saved_report = json.loads(Path(__file__).with_name("audit.json").read_text())
        cls.geometry = saved_report["geometry"]
        cls.analysis = saved_report["analysis"]

    def test_recompute(self):
        self.assertEqual(summarize(self.raw, self.prior, self.geometry), self.analysis)
        self.assertEqual(self.geometry["total"]["steps"], 5800)
        self.assertEqual(self.geometry["total"]["trials"], 495)

    def test_both_legs(self):
        for case in CASES:
            bills = self.analysis[case]["bills"]
            cost = 990 if case == "L" else 11600
            for k in ARMS:
                c = bills[k]
                self.assertEqual(c["barrier"], cost)
                self.assertEqual(c["full"], c["hot"]+3*(495+6+6*(k == "Xc")))
                self.assertEqual(c["all"], c["cold"]+c["stress"]+c["minimal"]+c["full"])
                self.assertEqual(c["hot"], c["deliver"]+c["barrier"])
            self.assertEqual(bills["Fc"]["minimal"]-bills["T"]["minimal"], 495)
            self.assertGreater(bills["Fc"]["cold_full"], bills["T"]["cold_full"])

    def test_learned_vs_direct(self):
        b, h, l = (self.analysis[key]["bills"] for key in CASES)
        for k in ARMS:
            self.assertEqual(b[k]["hot"]-l[k]["hot"], 2*(5800-495))
            self.assertEqual(b[k]["full"]-l[k]["full"], 2*(5800-495))
            self.assertEqual(self.analysis["H"]["outcomes"][k]["octets"], 0)
        for j in (b, l):
            self.assertEqual(j["T"]["hot"]-j["Fc"]["hot"], 1)
            self.assertEqual(j["T"]["live"], j["Fc"]["live"])
            self.assertEqual(j["D"]["live"]-j["Fc"]["live"], 36)
        self.assertEqual(h["D"]["hot"], h["T"]["hot"])
        self.assertEqual(h["D"]["hot"], h["Fc"]["hot"])
        self.assertEqual(h["Xc"]["hot"]-h["D"]["hot"], 495-84)
