"""Aggregate constraints and pairing. No original traces or SDK."""
from copy import deepcopy
from unittest import TestCase

from .audit import load, validate


class Totals(TestCase):
    def setUp(self):
        self.doc = load("results")
        self.teaching = load("training")

    def test_pairs(self):
        all_rows = validate(self.doc, self.teaching)
        for (stage, contract, order, mode), row in all_rows.items():
            reverse = all_rows[stage, contract, 1-order, mode]
            for field in ("filled", "need", "rows", "matched", "expanded",
                          "extra", "max_refs", "max_legs", "ready", "spills"):
                self.assertEqual(row[field], reverse[field])

    def test_bounds(self):
        limits = load("layouts")
        all_rows = validate(self.doc, self.teaching)
        for (stage, contract, order, mode), row in all_rows.items():
            if contract == "min":
                bounds = limits[stage]
                self.assertTrue(bounds["lower"] <= row["filled"] <= bounds["upper"])
                self.assertNotEqual(int(bounds["layouts"][row["filled"]-bounds["lower"]]), 0)
                self.assertLessEqual(row["extra"], row["filled"])

    def test_broken(self):
        for field in ("rows", "need", "extra", "early", "max_legs"):
            doc = deepcopy(self.doc)
            doc["results"]["first_min_0_D"][doc["columns"].index(field)] += 1
            with self.assertRaises(ValueError):
                validate(doc, self.teaching)
