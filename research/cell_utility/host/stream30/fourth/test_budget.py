"""Independent aggregate checks on published anonymous totals."""
from copy import deepcopy
from unittest import TestCase

from .audit import check, load


class Aggregate(TestCase):
    def setUp(self):
        self.data = load("results")
        self.train = load("training")

    def test_totals(self):
        cells = check(self.data, self.train)
        for k, row in cells.items():
            self.assertGreaterEqual(row["cpu"], row["audit_cpu"])
            self.assertGreaterEqual(row["charged"], row["cpu"])
            self.assertEqual(k[-1] in "DAE", row["charged"] == row["cpu"])
            self.assertGreaterEqual(row["bytes"], 1)

    def test_controls(self):
        controls = self.data["checks"]
        if controls["positive"]:
            self.assertEqual(controls["discard"], [2, 1, 0, 1, 2, 0])
            self.assertEqual(controls["deny_demand"], [1, 1, 0, 0, 1, 0])
            self.assertEqual(controls["withdraw_teacher"][-1], 1)

    def test_reconciliation(self):
        for name in ("n", "taken", "delivered", "scans", "output", "hit"):
            copy = deepcopy(self.data)
            copy["results"]["F0_C_2_0"]["T"][copy["columns"].index(name)] += 1
            with self.assertRaises(ValueError):
                check(copy, self.train)
