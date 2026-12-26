from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import live, train


class Controls(unittest.TestCase):
    def test_frozen(self):
        lock = json.loads((train.HERE/"lock.json").read_bytes())
        report = json.loads((train.HERE/"results.json").read_bytes())
        panel = report["results"]
        self.assertEqual(live.gate(panel), report["gate"])
        self.assertTrue(report["pristine"])
        self.assertEqual(set(panel), set(train.CONTROLS) | {train.MAIN})
        for record in (report, lock):
            for key, digest in record["sources"].items():
                self.assertEqual(sha256((train.HERE/key).read_bytes()).hexdigest(), digest)
        for item in panel.values():
            self.assertAlmostEqual(item["complete"] - sum(item["cost"].values()), item["net"])
            self.assertAlmostEqual(item["paired"]["delta"], panel[train.MAIN]["net"] - item["net"])
            self.assertEqual(float(F(item["exact"])), item["net"])
            self.assertEqual(item["unauthorized"], 0)
            self.assertLessEqual(item["write"], item["confirmations"])
            self.assertLessEqual(item["confirmations"], item["complete"])
            self.assertGreaterEqual(item["paths"], 7392)
        self.assertEqual(panel["mix3"]["revealed"]["lower"], lock["old_pending_cancel"]["revealed"])
        self.assertLessEqual(F(panel[train.MAIN]["revealed"]["upper"]), train.sol.s.LIMIT)
