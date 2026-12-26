from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import live, train


class Results(unittest.TestCase):
    def test_controls(self):
        report = json.loads((train.HERE/"results.json").read_bytes())
        for path, digest in report["sources"].items():
            self.assertEqual(sha256((train.HERE/path).read_bytes()).hexdigest(), digest)
        self.assertTrue(report["disjoint"])
        for panel in report["data"].values():
            for study in [*panel["sources"].values(), panel["overall"]]:
                models = study["scores"]
                for high, low in live.PAIRS:
                    change = F(models[high]["exact"]) - F(models[low]["exact"])
                    self.assertEqual(change, F(study["paired"][high+"-"+low]["exact"]))
                if "structure" not in study:
                    continue
                limits = study["structure"]
                self.assertLessEqual(limits["scoped_single_upper"], limits["single_upper"])
                self.assertLessEqual(limits["single_upper"], limits["calls"])
                for k, sample in models.items():
                    self.assertEqual(sample["tasks"]+sample["missing_tasks"], 33)
                    if k != "best_candidate":
                        self.assertLessEqual(sample["complete"], limits["reachable"])
                        self.assertEqual(sample["messages"], limits["messages"])
                        self.assertEqual(sample["expected"] - sample["missing"],
                                         sample["proposed"] - sample["excess"])
                        self.assertLessEqual(sample["mean"], models["best_candidate"]["mean"])
