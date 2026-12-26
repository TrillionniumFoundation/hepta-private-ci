from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import live, train


class Replay(unittest.TestCase):
    def test_run(self):
        x = json.loads((train.HERE/"results.json").read_bytes())
        self.assertTrue(x["disjoint"])
        for k, v in x["sources"].items():
            self.assertEqual(sha256((train.HERE/k).read_bytes()).hexdigest(), v)
        for panel in (x["overall"], *x["panels"].values()):
            scores = panel["scores"]
            self.assertEqual(F(scores["none"]["exact"]), 0)
            for high, low in live.PAIRS:
                delta = F(scores[high]["exact"]) - F(scores[low]["exact"])
                self.assertEqual(delta, F(panel["paired"][high+"-"+low]["exact"]))
            if "support" in panel:
                for stats in scores.values():
                    self.assertEqual(stats["all"]["n"], panel["support"]["total"])
                    self.assertEqual(stats["known"]["n"], panel["support"]["known"])
                    self.assertEqual(stats["need"]["n"], panel["support"]["target"])
                    for category in ("all", "known", "need"):
                        counts = stats[category]
                        self.assertEqual(counts["net"], counts["hit"]-counts["extra"])
                        self.assertEqual(counts["wanted"]-counts["missing"],
                                         counts["proposed"]-counts["extra"])
                        self.assertLessEqual(counts["hit"], counts["triggered"])
                        self.assertLessEqual(counts["hit"], counts["nonempty"])
                    self.assertEqual(stats["all"]["hit"], stats["need"]["hit"])

    def test_nonempty_precision(self):
        from collections import Counter
        self.assertIsNone(live.summarize(Counter(n=2))["precision"])
        data = live.summarize(Counter(n=4, triggered=2, nonempty=3, hit=1))
        self.assertEqual(data["precision"], .5)
        self.assertAlmostEqual(data["recall"], 1/3)
