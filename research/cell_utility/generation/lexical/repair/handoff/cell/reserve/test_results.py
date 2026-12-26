"""Reconcile the native coverage, exact price boundaries, and every propagated refusal."""
from fractions import Fraction
import json
from pathlib import Path
import unittest


class Receipt(unittest.TestCase):
    def test_costs(self):
        here = Path(__file__).resolve().parent
        lock = json.loads((here/"lock.json").read_text())
        results = json.loads((here/"results.json").read_text())
        runs = lock["runs"]
        self.assertEqual(len(runs), 18)
        self.assertEqual(lock["model_bytes"], sum(row["bytes"]["mean"]*32 for row in runs.values()))
        self.assertEqual(runs["R9"]["teacher"], runs["P41"]["teacher"])
        first = runs["R9"]
        self.assertEqual(first["steps"]["mean"]-41, first["idle"]["mean"])
        for k, row in runs.items():
            self.assertEqual(row["passed"]["low"], 82)
            self.assertEqual(row["misses"]["high"], 0)
            for i, name in enumerate(("A", "B")):
                c = row[f"coverage_{i}"]
                self.assertEqual(lock["truth"][k]["accepted"][name], c)
                if k.startswith("R"):
                    self.assertGreaterEqual(c["low"], 2**(int(k[1:])-1))
            for p in results["panels"].values():
                n = p["n"]
                method = p["methods"][k]
                self.assertEqual(method["joint"]["passed"]["low"], n)
                self.assertEqual(method["average_rejected"],
                                 (method["A"]["rejected"]["mean"]+method["B"]["rejected"]["mean"])/2)
                if k in ("R9", "P41"):
                    self.assertEqual(method["weaker"]["low"], n)
                for name in ("joint", "A", "B"):
                    model = method[name]
                    self.assertEqual(model["accepted"], model["passed"])
                    self.assertEqual(model["accepted"]["mean"]+model["rejected"]["mean"], n)
                    self.assertEqual(model["reads"]+model["writes"]["mean"]+model["accepted"]["mean"],
                                     model["calls"]["mean"])
        large = results["panels"]["large"]["methods"]
        intervals = results["teacher_intervals"]
        windows = []
        for k, pair in intervals.items():
            lo, hi = map(Fraction, pair)
            windows.append((lo, hi))
            for price in (lo, hi):
                bills = {j: Fraction(r["teacher"]["mean"])+price*Fraction(large[j]["average_rejected"])
                         for j, r in runs.items()}
                self.assertEqual(bills[k], min(bills.values()))
        covered = Fraction(0)
        for lo, hi in sorted(windows):
            self.assertLessEqual(lo, covered)
            covered = max(hi, covered)
        self.assertEqual(covered, 1)
