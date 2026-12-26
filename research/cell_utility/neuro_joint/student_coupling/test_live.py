from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import live, train


class Rollout(unittest.TestCase):
    def test_replay_exact_costs(self):
        report = json.loads((train.HERE/"results.json").read_bytes())
        lock = json.loads((train.HERE/"lock.json").read_bytes())
        panel = report["results"]
        self.assertTrue(report["pristine"])
        self.assertEqual(report["gate"], live.gate(panel, lock["accuracy"]))
        self.assertEqual(lock["sources"], train.sources())
        for file, stamp in report["sources"].items():
            self.assertEqual(sha256((train.HERE/file).read_bytes()).hexdigest(), stamp)
        self.assertEqual(set(panel), set(train.KEYS))
        for key, item in panel.items():
            self.assertGreaterEqual(item["paths"], 7392)
            self.assertLessEqual(item["write"], item["confirmations"])
            self.assertLessEqual(item["confirmations"], item["complete"])
            self.assertEqual(item["unauthorized"], 0)
            self.assertEqual(item["net"], float(F(item["exact"])))
            self.assertAlmostEqual(item["net"], item["complete"] - item["wrong_proposal"]
                                   - .1 * (1 - item["covered"] + item["questions"]))
            self.assertAlmostEqual(item["paired"]["delta"], panel[train.MAIN]["net"] - item["net"])
            self.assertLessEqual(F(item["worst_independent"]), F(item["risk"]["upper"]))
            for name, proof in live.profile(lock, key).items():
                self.assertEqual(proof, item[name])
                self.assertLessEqual(F(proof["lower"]), F(proof["upper"]))
                if key.startswith("mix") and name == "risk":
                    self.assertLessEqual(F(proof["upper"]), train.s.LIMIT)

    def test_revelation_and_prior_joint_model(self):
        report = json.loads((train.HERE/"results.json").read_bytes())
        panel = report["results"]
        self.assertGreater(F(panel["joint3"]["risk"]["lower"]), train.s.LIMIT)
        self.assertGreater(F(panel[train.MAIN]["revealed"]["lower"]), train.s.LIMIT)
        self.assertEqual(panel["safe3"]["write"], 0)
        self.assertEqual(panel["safe3"]["wrong_proposal"], 0)
