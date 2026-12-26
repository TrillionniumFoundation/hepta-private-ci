"""Audit the reported first-question prices, delivery and withdrawal counts."""
from fractions import Fraction
import json
from pathlib import Path
import unittest

from ..policy import MAIN
from .threshold import Market, RULES


HERE = Path(__file__).parent


class Review(unittest.TestCase):
    def test_rates(self):
        data = json.loads((HERE/"threshold.json").read_text())
        for h in (5, 10, 20, 41):
            for condition in RULES:
                item = data["scenarios"][str(h)][condition]
                limit = Fraction(item["rate"])
                example, unit = item["witness"], item["unit"]
                engine = Market(MAIN[:h], condition)
                self.assertEqual(engine.none, item["no_errors"])
                self.assertEqual(item["once_plan"], engine.once()._asdict())
                self.assertEqual(limit, Fraction(engine.none-example["errors"], example["reads"]))
                self.assertGreaterEqual(limit, Fraction(item["once"]))
                self.assertEqual(unit["reads"] > 0, limit > 1)
                self.assertLessEqual(unit["errors"]+unit["reads"], engine.none)
                self.assertLessEqual(engine.none-unit["errors"], limit*unit["reads"])
                if condition == "missing":
                    self.assertEqual(engine.none, 60*h)
        old = json.loads((HERE.parent/"theory.json").read_text())
        self.assertEqual(data["scenarios"]["41"]["next"]["unit"]["errors"],
                         old["main"]["vote"]["total"]["errors"])
        self.assertEqual(data["scenarios"]["41"]["missing"]["unit"]["reads"],
                         old["main"]["prior"]["total"]["teacher_reads"])

    def test_pairs(self):
        data = json.loads((HERE/"results.json").read_text())
        baseline = json.loads((HERE.parent/"results.json").read_text())
        for key, pair in data["pairs"].items():
            old = baseline["runs"]["vote" if key == "cold" else "prior_vote"]
            summary = pair["comparison"]
            self.assertEqual(summary["pairs"]+summary.get("unavailable", 0), 24)
            for mode, run in pair["runs"].items():
                actual, model = run["service"], run["native"]
                self.assertEqual(actual["reads"], old["total"]["service_reads"])
                self.assertEqual(actual["tasks"], 984)
                self.assertEqual(actual["applications"], 984 if mode == "dense"
                                 else actual["informative"])
                self.assertEqual(run["feedback"]["feedback_n"],
                                 run["teaching"]["demos"]+actual["applications"])
                self.assertEqual(model["weights"], model["loads"]*986)
                self.assertEqual(model["query_n"], 984)
                check = run["withdrawal"]
                self.assertEqual(check["after_n"], summary["pairs"]*41)
                self.assertEqual(check["duplicates_blocked"], summary["pairs"])
                self.assertEqual(check["blocked"], summary["pairs"])
            self.assertEqual(summary["extra"], pair["runs"]["select"]["withdrawal"]["new_size"]
                             - pair["runs"]["dense"]["withdrawal"]["new_size"])


if __name__ == "__main__":
    unittest.main()
