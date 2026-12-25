"""Read-only regression tests on the first five completed validation shards."""
import copy
import json
from pathlib import Path
import unittest
from inspect_arms import Combined, PRIOR, audit, freeze, inspect, read
from budget import analyze
from read_final import manifest


class TestBoundaries(unittest.TestCase):
    def test_partial_c(self):
        report, _ = inspect([])
        self.assertEqual(report["candidates"], 40)
        self.assertEqual(report["missing"], [5, 6, 7])
        self.assertFalse(report["frozen"])
        with self.assertRaisesRegex(ValueError, "Incomplete C"):
            freeze([])

    def test_stale_manifest(self):
        with self.assertRaises(AssertionError):
            manifest(PRIOR / "scan_extended_receipts.json", "0" * 64)

    def test_duplicate(self):
        with self.assertRaises(AssertionError):
            inspect([PRIOR / "scan_extended_receipts.json"])

    def test_gate_tamper(self):
        base = read("scan_extended_receipts.json")
        mutations = [("source_sha256",), ("params_sha256",), ("study","local_C_selected"),
                     ("study","fixed_primary"), ("study","shard","F_predictions_evaluated"),
                     ("study","baseline_prediction_sha256","new")]
        for path in mutations:
            rows = copy.deepcopy(base)
            r = next(j for j in rows if (j.get("study") or {}).get("shard",{}).get("index") == 4)
            for k in path[:-1]:
                r = r[k]
            r[path[-1]] = True if path[-1] == "F_predictions_evaluated" else "modified"
            with self.subTest(field=path):
                with self.assertRaises(AssertionError):
                    audit(Combined(rows))

    def test_budget(self):
        snap = Path(__file__).with_name("budget_first40.json")
        self.assertEqual(analyze([]), json.loads(snap.read_bytes()))


if __name__ == "__main__":
    unittest.main()
