"""Dataset-free aggregate checks. No SDK or user interaction required."""
from copy import deepcopy
from unittest import TestCase

from .audit import budget, load, teaching


class Aggregate(TestCase):
    def setUp(self):
        self.data, self.dev = load("results"), load("training")

    def test_every_arm(self):
        rows = budget(self.data, self.dev)
        self.assertEqual(len(rows), 56)
        for key, row in rows.items():
            self.assertGreaterEqual(row["cpu"], row["audit_cpu"])
            self.assertGreaterEqual(row["wall"], row["audit"])
            self.assertGreater(row["bytes"], 0)
            if key[-1] in "DAE":
                self.assertEqual(row["cpu"], row["cpu_plus_training"])
            else:
                self.assertGreater(teaching(self.dev, key[-1], 1), 0)

    def test_consistency_breaks(self):
        for k in ("delivered", "demand", "hit", "scans", "lookup", "pred"):
            doc = deepcopy(self.data)
            doc["results"]["first_2_0"]["D"][doc["columns"].index(k)] += 1
            with self.assertRaises(ValueError):
                budget(doc, self.dev)

    def test_score_frozen(self):
        self.dev["frozen"]["selected"]["B"] = "A"
        with self.assertRaises(ValueError):
            budget(self.data, self.dev)
