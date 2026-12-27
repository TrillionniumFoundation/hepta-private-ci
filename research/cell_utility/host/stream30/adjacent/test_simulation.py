"""Paired allocation checks on the simulated review rows only."""
from copy import deepcopy
from unittest import TestCase
from .audit import read
from .sim_audit import validate


class Positions(TestCase):
    def test_layers(self):
        rows, cells = validate(read("simulation"))
        self.assertEqual(sum(v["batches"] for v in rows.values()), 2794)
        for stage in ("first", "repeat"):
            for part in cells[stage, "F"]:
                for m in "HTG":
                    self.assertEqual(cells[stage, m][part], cells[stage, "F"][part])
                if part.startswith("wide"):
                    for m in "HTUXG":
                        self.assertEqual(cells[stage, m][part]["early"], 0)
        self.assertEqual(cells["first", "J"]["wide2"]["matched"], 3)
        self.assertEqual(cells["repeat", "J"]["wide2"]["matched"], 3)

    def test_exclusions(self):
        data = read("simulation")
        for field in ("rows", "used", "misses", "n", "early", "matched"):
            doc = deepcopy(data)
            doc["cells"]["first_F"]["wide2"][data["parts"].index(field)] += 1
            with self.assertRaises(ValueError):
                validate(doc)
