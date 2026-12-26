"""Reconcile SDK interruptions, post-approval version checks and logical user costs."""
import json
from pathlib import Path
import unittest


class SDKTotals(unittest.TestCase):
    def test_receipts(self):
        result = json.loads(Path(__file__).with_name("results.json").read_text())
        groups = result["groups"]
        for key, row in groups.items():
            self.assertEqual(row["model_calls"], row["interruptions"]+row["runs"])
            self.assertEqual(row["interruptions"], row["approved"]+row["denied"])
            self.assertEqual(row["entered"], row["approved"])
            self.assertEqual(row["calls"], row["writes"]+row["checks"]+row["questions"])
            self.assertEqual(row["entered"]-row["blocked"],
                             row["writes"]+row["checks"]+row["questions"]//6)
            self.assertEqual(row["checks"], row["completed"])
            self.assertEqual(row["passed"], row["completed"])
            if key in {"large", "small", "retained_B"}:
                self.assertEqual(row["completed"]+row["uncertain"], row["runs"])
                self.assertEqual(row["questions"], 6*row["runs"])
            else:
                self.assertEqual(row["writes"], 8 if key == "after_one" else 0)
                self.assertEqual(row["checks"], 0)
                self.assertEqual(row["questions"], 0 if key == "deny_ask" else 48)
                self.assertEqual(row["blocked"], 8 if key == "expired" else 0)
        self.assertEqual(groups["large"]["passed"], 160)
        self.assertEqual(groups["small"]["passed"], 82)
        self.assertLessEqual(groups["retained_B"]["passed"], 8)
        self.assertEqual(result["pipe"]["total"], result["pipe"]["sent"]+result["pipe"]["received"])
