"""Independently reconstruct coverage and charged protocol envelopes from the public aggregates."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import unittest

from .summary import report

HERE = Path(__file__).resolve().parent


@unittest.skipUnless((HERE/"results.json").exists(), "development replay pending")
class Released(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = json.loads((HERE/"results.json").read_text())
        cls.known = json.loads((HERE.parent/"startup"/"results.json").read_text())["streams"]

    def test_all_points(self):
        self.assertEqual(set(self.archive["streams"]), {"single", "parallel", *self.known})
        for name, rows in self.archive["streams"].items():
            artificial = name not in self.known
            if not artificial:
                for key in ("wrong", "commands", "events", "windows", "trials"):
                    self.assertEqual(rows["profile"][key], self.known[name]["stream"][key])
            stops = (7, 8) if artificial else (64, 127, 148)
            expected = Counter(product(stops, ("done", "consumed"), range(1+int(artificial))))
            points = [(x["trial"], x["phase"], x["repeat"]) for x in rows["paired"]]
            self.assertEqual(len(points), len(set(points)))
            self.assertEqual(Counter(points)+Counter((t, "consumed", 0) for t in rows["no_window"]), expected)
            for row in rows["paired"]:
                regular, direct = row["regular"], row["direct"]
                self.assertEqual((regular["started"], direct["started"], direct["restart"]["started"]), (3, 0, 3))
                self.assertEqual((regular["ready_bytes"], direct["restart"]["ready_bytes"]), (78, 78))
                self.assertEqual((regular["control"], regular["host"]), (27, 30))
                self.assertGreater(regular["shutdown_bytes"], 0)
                self.assertEqual(regular["peer"] > 0, row["phase"] == "consumed")
                self.assertFalse(any(direct[k] for k in ("ready_bytes", "control", "host", "peer", "shutdown_bytes")))
                self.assertEqual(regular["first"], direct["first"])
                self.assertGreaterEqual(direct["first"], row["initial"])
                if artificial:
                    scale = 1 if name == "single" else 4
                    self.assertEqual(row["initial"], (row["trial"]-1)*scale)
                    self.assertEqual(regular["last"], row["trial"]*scale)
                for route in (regular, direct):
                    self.assertEqual(route["first"], route["last"])
                    self.assertEqual(route["stage"], row["phase"])
                    self.assertGreaterEqual(route["full_ns"], route["reply_ns"])
                    self.assertGreaterEqual(route["reply_ns"], route["ready_ns"])
                    self.assertEqual(route["costs"]["sender"]["transactions"], int(row["phase"] == "consumed"))
                    for peer in ("host", "reader"):
                        self.assertFalse(any(route["costs"][peer].values()))

    def test_timing_and_strict_bound(self):
        for values in report(self.archive).values():
            rows = values["all"]
            cost = rows["charged"]
            end = rows["continued_saved"]["total"]
            self.assertEqual(end, rows["regular"]["reply"]["total"]-rows["continued_total"]["total"])
            self.assertEqual(cost["remaining"]-cost["extra"], end)
            self.assertEqual(cost["uniform_threshold"] > 1, end > 0)
            self.assertEqual(cost["any_strict_max_count"] == rows["n"], end > 0)
