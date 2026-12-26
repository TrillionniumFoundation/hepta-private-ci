"""Independent checks of the physical bills, linear prices and panel totals."""
import json
from fractions import Fraction
from pathlib import Path
import unittest


class Bills(unittest.TestCase):
    def test_totals(self):
        here = Path(__file__).resolve().parent
        report = json.loads((here/"lock.json").read_text())
        score = json.loads((here/"results.json").read_text())
        total = report["total"]
        runs = report["runs"]
        self.assertEqual(total["runs"], 32*len(runs))
        self.assertEqual(total["counter_bytes"], 126*total["runs"]+12)
        for k in ("bytes", "up_bytes", "down_bytes", "headers", "payload", "empty"):
            self.assertEqual(total[k], 32*sum(row[k]["mean"] for row in runs.values()))
        self.assertEqual(total["bytes"], total["up_bytes"]+total["down_bytes"])
        self.assertSetEqual(set(score["qualified"]), set(runs))
        for key, row in runs.items():
            self.assertEqual(row["new"]["low"], 153)
            self.assertEqual(row["passed"]["low"], 82)
            self.assertEqual(row["teacher_requests"]["mean"]+row["student_requests"]["mean"], 733)
            self.assertEqual(row["headers"]["mean"], 4*row["rounds"]["mean"]-2*row["solo"]["mean"])
            self.assertEqual(row["headers"]["mean"], 2*row["waits"]["mean"])
            self.assertEqual(row["payload"]["mean"]+row["headers"]["mean"], row["bytes"]["mean"])
            if key.endswith("F"):
                self.assertEqual(row["bytes"]["mean"], 22*row["headers"]["mean"])
            for panel in score["panels"].values():
                result = panel["models"][key]
                self.assertEqual(result["perfect"], 32)
                self.assertEqual(result["rejected"]["high"], 0)
                self.assertEqual(result["calls"]["mean"], panel["controls"]["hand"]["calls"])
                self.assertEqual(result["changed"]["high"], 0)
        for k, interval in report["nondominated"].items():
            if interval == "unsupported":
                continue
            for endpoint in interval.values():
                p = Fraction(endpoint) if endpoint else Fraction(10**6)
                costs = {j: Fraction(r["bytes"]["mean"])+p*Fraction(r["teacher"]["mean"])
                         for j, r in runs.items()}
                self.assertEqual(costs[k], min(costs.values()))
