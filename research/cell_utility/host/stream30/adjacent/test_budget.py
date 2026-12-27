"""Reject miscounted substitutions and group totals without opening the SDK or public inputs."""
from copy import deepcopy
from unittest import TestCase
from .audit import read, validate


class Aggregate(TestCase):
    def test_replay(self):
        data, train = read("results"), read("training")
        rows = validate(data, train)
        self.assertEqual(sum(r["runners"] for r in rows.values()), 4064)
        self.assertEqual(sum(r["calls"] for r in rows.values()), 5184)
        self.assertEqual(sum(r["searches"] for r in rows.values()), 5984)
        for (stage, delay, order, mode), row in rows.items():
            self.assertEqual(row["wanted"], 4 if stage == "first" else 9)
            self.assertEqual(row["available"], row["wanted"])
            if mode in "DX":
                self.assertEqual(row["proposals"], 0)
            if mode == "F":
                self.assertEqual(row["wanted"], row["taken"])

    def test_failure(self):
        data, train = read("results"), read("training")
        for col in ("calls", "scans", "waste", "misses", "prior", "runners", "edge", "empty"):
            doc = deepcopy(data)
            doc["results"]["first_2_0_D"][data["columns"].index(col)] += 1
            with self.assertRaises(ValueError):
                validate(doc, train)
        doc = deepcopy(data)
        doc["cells"]["first_F"]["11"][5] -= 1
        with self.assertRaises(ValueError):
            validate(doc, train)
        doc = deepcopy(data)
        doc["oracle"]["first"][0] = 0
        with self.assertRaises(ValueError):
            validate(doc, train)
