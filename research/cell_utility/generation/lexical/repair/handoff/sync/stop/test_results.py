"""Check bills and independent exact witnesses, including the no-claim case."""
from fractions import Fraction
import json
from pathlib import Path
import unittest
from .certificate import certify


def load(name):
    return json.loads(Path(__file__).with_name(name+".json").read_text())


class Audit(unittest.TestCase):
    def test_certificates(self):
        runs = load("lock")["runs"]
        proofs = load("certificate")
        self.assertEqual(proofs, certify(runs))
        self.assertSetEqual(set(proofs), {k for k in runs if k.startswith(("E", "H"))})
        for k, item in proofs.items():
            a, b = item["first"], item["second"]
            self.assertTrue(a.startswith("P") and b.startswith("P"))
            t = Fraction(item["weight_second"])
            self.assertTrue(0 <= t <= 1)
            for key in ("teacher", "bytes", "waits", "idle"):
                x, y, z = [Fraction(runs[name][key]["mean"]) for name in (a, b, k)]
                gap = z - (1-t)*x - t*y
                self.assertEqual(gap, Fraction(item["saving"][key]))
                self.assertGreaterEqual(gap, 0)
                if key == "teacher":
                    self.assertEqual(gap, 0)
        runs["E1"]["bytes"]["mean"] = 0
        self.assertIsNone(certify(runs)["E1"])

    def test_cost_and_score(self):
        lock, score = load("lock"), load("results")
        rows = lock["runs"]
        self.assertSetEqual(set(score["qualified"]), set(rows))
        self.assertEqual(lock["total"]["runs"], 30*32)
        self.assertEqual(lock["total"]["counter_bytes"], 30*32*190+12)
        for key in ("bytes", "up_bytes", "down_bytes", "headers", "payload", "empty"):
            self.assertEqual(lock["total"][key], 32*sum(row[key]["mean"] for row in rows.values()))
        for key, row in rows.items():
            self.assertEqual(row["passed"]["low"], 82)
            self.assertEqual(row["drift"]["high"], 0)
            self.assertEqual(row["requests"]["high"], 733)
            self.assertEqual(row["coverage"]["low"], 256)
            if key.startswith("old"):
                diff = lock["comparisons"]["differences"][key[3:]+"_minus_"+key]
                for field in ("payload", "teacher", "idle"):
                    self.assertEqual(diff[field]["equal"], 32)
                self.assertLessEqual(diff["headers"]["high"], 0)
            for panel in score["panels"].values():
                actual = panel["models"][key]
                self.assertEqual(actual["perfect"], 32)
                self.assertEqual(actual["calls"]["mean"], panel["controls"]["hand"]["calls"])
                self.assertEqual(actual["changed"]["high"], 0)
                self.assertEqual(actual["rejected"]["high"], 0)
