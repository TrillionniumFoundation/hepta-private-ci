"""Counts, pressure and outcome integrity for the paired measurements."""
from copy import deepcopy
from unittest import TestCase

from .audit import load, reconcile


class Totals(TestCase):
    def setUp(self):
        self.trials, self.requirements = load("results"), load("counts")

    def test_paired(self):
        data = reconcile(self.trials, self.requirements)
        for (g, t, m, c), values in data.items():
            paired = data[g, "1" if t == "0" else "0", m, c]
            for k in ("calls", "runners", "same", "prior", "empty", "slots", "size", "scans"):
                self.assertEqual(values[k], paired[k])

    def test_changes(self):
        for k in ("calls", "scans", "same", "prior", "runners", "empty"):
            altered = deepcopy(self.trials)
            altered["results"]["first17_0_full_raw"][altered["columns"].index(k)] += 1
            with self.assertRaises(ValueError):
                reconcile(altered, self.requirements)

    def test_inventory(self):
        counts = deepcopy(self.requirements)
        counts["first33"]["bounds"]["n"] += 1
        with self.assertRaises(ValueError):
            reconcile(self.trials, counts)
