"""Reconcile completed actions, denied operations, and paired ordinary steps."""
import json
from pathlib import Path
import unittest


class Accounting(unittest.TestCase):
    def test_local(self):
        here = Path(__file__).resolve().parent
        local = json.loads((here/"lock.json").read_text())["L9"]
        prior = json.loads((here.parent.parent/"reserve"/"lock.json").read_text())["runs"]["R9"]
        self.assertEqual(local["teacher"], prior["teacher"])
        self.assertEqual(local["wait_steps_saved"], prior["idle"])
        self.assertEqual(local["release"]["mean"], (prior["prefix_0"]["mean"]+
                         prior["prefix_1"]["mean"]+prior["idle"]["mean"])/2)
        self.assertEqual(local["steps"]["high"], 41)
        self.assertEqual(local["sent"]["mean"], 44)
        self.assertEqual(local["received"]["high"], 0)
        self.assertEqual(local["passed"]["low"], 82)
        self.assertEqual(local["requests"]["high"], 733)

    def test_sdk(self):
        result = json.loads(Path(__file__).with_name("results.json").read_text())
        for k, sample in result["groups"].items():
            row = sample["both"]
            for field in row:
                self.assertEqual(row[field], sample["A"][field]+sample["B"][field])
            self.assertEqual(row["runs"], 160)
            self.assertEqual(row["completed"]+row["refused"]+row["blocked_repeat"], 160)
            self.assertEqual(row["old_checks"]+row["repeated"], 0)
            self.assertEqual(row["fresh_checks"], row["completed"])
            self.assertEqual(row["old_writes"], 160 if k.endswith("after_one") else 0)
            self.assertEqual(row["old_blocked"], 160 if k.endswith("expired") else 0)
            self.assertEqual(row["old_denied"], row["old_writes"])
            for side in ("old", "fresh"):
                self.assertEqual(row[side+"_approved"], row[side+"_entered"])
                self.assertEqual(row[side+"_questions"], 960)
                self.assertEqual(row[side+"_interruptions"], row[side+"_approved"]+row[side+"_denied"])
                self.assertEqual(row[side+"_model_calls"], row[side+"_interruptions"]+160)
                self.assertEqual(row[side+"_calls"], 960+row[side+"_writes"]+row[side+"_checks"])
            self.assertLessEqual(row["passed"], row["completed"])
