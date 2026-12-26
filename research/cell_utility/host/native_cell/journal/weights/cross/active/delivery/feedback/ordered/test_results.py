"""Checks requiring only the aggregated reports and source tree."""
from itertools import product
import json
from pathlib import Path
import unittest

from ..solo.verifier import windows
from .audit import ARMS, CASES, lengths, prior_count, saved, summarize, uniform
from .codec import body, rank


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.prior = saved()
        report = json.loads(Path(__file__).with_name("audit.json").read_text())
        cls.design, cls.report = report["geometry"], report["analysis"]

    def test_forward_order(self):
        for s in range(1, 7):
            for prefix in product(range(3), repeat=s-1):
                observed = windows([*prefix, 0])
                for mode in (None, 0, 9, 11, 31):
                    index = prior_count(observed, mode)
                    self.assertEqual(rank(observed, mode), index)
                    for case in CASES:
                        self.assertEqual(len(body(case, index, s)), lengths(s, index)[case])
        for s in range(1, 9):
            size = 3**(s-1)
            for case in CASES:
                self.assertEqual(sum(len(body(case, j, s)) for j in range(size)), size*uniform(s)[case])

    def test_recompute(self):
        calculated = summarize(self.raw, self.prior, self.design)
        self.assertEqual(calculated, self.report)
        self.assertEqual(self.design["summary"]["trials"], 495)
        for group in calculated.values():
            self.assertEqual(group["outcomes"]["Fc"]["learned"], 495)
            self.assertEqual(group["outcomes"]["Xc"]["learned"], 84)
            for k in ARMS:
                b = group["bills"][k]
                self.assertEqual(b["all"], b["cold"]+b["minimal"]+b["full"]+b["probes"])
                self.assertEqual(b["full"], b["hot"]+3*(495+6+6*(k == "Xc")))

    def test_length_fee(self):
        k, c = (self.report[case]["bills"] for case in CASES)
        for arm in ARMS:
            extra = 411 if arm == "Xc" else 0
            self.assertEqual(k[arm]["header"]-c[arm]["header"], extra)
            self.assertLessEqual(k[arm]["hot"]-extra, c[arm]["hot"])
            self.assertEqual(k[arm]["dedicated_live"]-k[arm]["live"], 501-extra)
            self.assertGreater(k[arm]["dedicated_hot"], c[arm]["hot"])
        self.assertLess(k["A"]["hot"], k["P"]["hot"])
        self.assertEqual(c["A"]["hot"], c["P"]["hot"])
        for group in (k, c):
            self.assertLess(group["Fc"]["hot"], group["T"]["hot"])
            self.assertGreater(group["Fc"]["hot"], group["D"]["hot"])
            self.assertGreater(group["Fc"]["hot"], group["P"]["hot"])
            self.assertGreater(group["Fc"]["cold_full"], group["T"]["cold_full"])
