"""Check that executed effects, prevented deliveries and charges all reconcile."""
from hashlib import sha256
import json
from pathlib import Path
import unittest


class Receipts(unittest.TestCase):
    def test_receipts(self):
        here = Path(__file__).resolve().parent
        lock = json.loads((here/"lock.json").read_text())
        result = json.loads((here/"results.json").read_text())
        self.assertEqual(lock["reader_source"], sha256((here/"reader.rs").read_bytes()).hexdigest())
        n = lock["runs"]
        self.assertEqual(lock["truth_tables"]["checks"], n*3*256)
        self.assertEqual(lock["model_bytes"], n*lock["before_transfer"]["bytes"]["mean"])
        events = result["events"]
        self.assertEqual(events["cold"], n*3)
        self.assertEqual(events["prior_completed"], n*2)
        for k in ("A", "B", "reader"):
            self.assertEqual(events[k+"_discarded_native"]+events[k+"_discarded_host"], n)
            self.assertEqual(events["disabled_after_"+k], n)
        self.assertEqual(events["last_discarded_host"]+events["last_discarded_native"], 2*n)
        self.assertEqual(events["unexpected_execution"]+events["unexpected_dispatch"], 0)
        for panel in result["panels"].values():
            for k, quantity in (("native_executions", "accepted"), ("native_writes", "writes")):
                self.assertEqual(panel[k], n*sum(r[quantity]["mean"] for r in panel["models"].values()))
            for name, r in panel["models"].items():
                self.assertEqual(r["passed"], r["accepted"])
                self.assertEqual(r["failed"]["high"]+r["changed"]["high"], 0)
                self.assertEqual(r["reads"]+r["accepted"]["mean"]+r["writes"]["mean"], r["calls"]["mean"])
                self.assertEqual(r["accepted"]["mean"]+r["rejected"]["mean"], panel["n"])
                if name == "joint":
                    self.assertEqual(r["perfect"], n)
                else:
                    self.assertLessEqual(r["accepted"]["high"], 8)
