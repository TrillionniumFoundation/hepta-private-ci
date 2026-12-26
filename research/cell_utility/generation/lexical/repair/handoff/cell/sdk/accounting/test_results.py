"""Check the public panel totals without importing the SDK or model stack."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from .check import verify

HERE = Path(__file__).resolve().parent


class Accounting(unittest.TestCase):
    def test_recompute(self):
        replay = subprocess.check_output([sys.executable, "-I", "-B", str(HERE/"check.py"),
                                          str(HERE/"results.json")])
        self.assertEqual(replay, (HERE/"derived.json").read_bytes())
        counts = json.loads(replay)["panels"]
        self.assertEqual(sum(group["experiment"]["slots"] for group in counts.values()), 242)
        self.assertEqual(sum(group["experiment"]["attempts"] for group in counts.values()), 2904)

    def test_debits(self):
        results = json.loads((HERE/"results.json").read_text())
        for p in results["panels"].values():
            n = p["summary"]["slots"]
            count = p["accounting"]
            self.assertEqual(count["payload"], 3*72*n)
            self.assertEqual(count["admitted"], count["before_commit"])
            self.assertEqual(count["admitted"], count["lost_reply"])
            self.assertEqual(count["previous"], 2*count["admitted"])
            self.assertEqual(count["pending"], 2*count["admitted"])
            self.assertEqual(p["observed"]["unconfirmed_effects"], n//2)
            lanes = p["summary"]["lanes"]
            self.assertEqual(lanes["unknown"]["incomplete_requests"], 7*n)
            for row in lanes.values():
                self.assertEqual(row["failed_audit"], 0)
                self.assertEqual(row["incomplete_requests"],
                                 row["missing"]*7 + row["partial"]*13 +
                                 (n-row["passed"]-row["partial"]-row["missing"])*6)
            for pair, stats in p["summary"]["pairs"].items():
                a, b = [lanes[k] for k in pair.split("-")]
                self.assertEqual(a["passed"]-b["passed"],
                                 stats["candidate_only"]-stats["reference_only"])
                # When both pass, they have the same audited order and number of writes.
                self.assertEqual(stats["both_request_delta"],
                                 (a["questions"]-b["questions"])*stats["both"]//n)

    def test_local_before_first_action(self):
        # A withdrawal before one edit keeps the same local model and untouched input.
        prior = json.loads((HERE.parent/"resume"/"results.json").read_text())
        panels = json.loads((HERE/"results.json").read_text())["panels"]
        for key in ("P3", "R9"):
            x = panels["large"]["summary"]["lanes"][key+"_local"]
            y = prior["groups"][key+"_expired"]["both"]
            self.assertEqual(x["passed"], y["passed"])
            self.assertEqual(x["no_consensus"], y["refused"])
            self.assertEqual(x["issued"], y["fresh_writes"])
            self.assertEqual(x["requests"], y["fresh_calls"])
            self.assertEqual(x["model_calls"], y["fresh_model_calls"])

    def test_inconsistent_total(self):
        for group, k in (("unknown", "confirmed"), ("P3_withdraw", "attempts"),
                         ("R9_joint", "approved"), ("rule", "passed")):
            results = json.loads((HERE/"results.json").read_text())
            results["panels"]["large"]["summary"]["lanes"][group][k] += 1
            with self.assertRaises(ValueError):
                verify(results)
