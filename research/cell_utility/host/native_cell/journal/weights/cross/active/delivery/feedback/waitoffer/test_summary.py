"""Compare actual evidence against independent pre-existing fixed-order calculations."""
from collections import Counter
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import unittest

from .availability import analyze
from .subsets import conditional


BASE = Path(__file__).parent
PATHS = {"paid": "paid", "wait": "later", "same": "same", "free": "best"}


def load(name):
    return json.loads((BASE/name).read_text())


class Aggregate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actual = load("results.json")
        cls.theory = load("availability.json")
        cls.previous = load("../option/ordinary.json")

    def test_receipts(self):
        for name, row in self.actual["arms"].items():
            for epoch, n, offers, original in (("1", 20, 48, 3152), ("2", 21, 32, 3252)):
                data = row[epoch]
                service, extra, lesson = data["service"], data["candidates"], data["lesson"]
                expected = self.previous["epochs"][epoch]["arms"].get(
                    PATHS.get(name), {"net": 0, "approved": 0})
                accepted = expected["approved"]
                tasks = n*120
                self.assertEqual(service["tasks"], tasks)
                self.assertEqual(service["misses"], service["reads"]-tasks)
                self.assertEqual(service["reads"]+lesson.get("reads", 0), original-expected["net"])
                self.assertEqual(data["prefix"]["learned"], 360)
                self.assertEqual(data["feedback"]["feedback_n"], 360+accepted)
                self.assertEqual(data["checks"]["empty"], 120)
                if epoch == "1":
                    self.assertEqual(data["checks"]["revoked"], 360+accepted)
                    self.assertEqual(data["checks"]["stale"], 120)
                    self.assertEqual(data["checks"]["claims"], tasks+lesson.get("tasks", 0))
                self.assertEqual(lesson.get("tasks", 0), offers if name == "paid" else 0)
                self.assertEqual(extra.get("terminals", 0), accepted-lesson.get("tasks", 0))
                self.assertEqual(extra.get("learned", 0), accepted-lesson.get("tasks", 0))
                count = offers if name in ("expiry", "cancel") else 0
                self.assertEqual(extra.get("restored", 0), count)
                self.assertEqual(extra.get("cleaned", 0), count)
                engine = data["execution"]["bind"]
                self.assertEqual(engine["predict"]["n"], tasks)
                self.assertEqual(engine["install"]["n"], 480+accepted+count)

    def test_denied(self):
        for name in ("deny", "cancel", "expiry", "missing"):
            row = self.actual["arms"][name]
            self.assertEqual(self.actual["paired"][name+"_vs_base"], {"0": 120})
            for i, n in enumerate((48, 32)):
                section = row[str(i+1)]
                meter = section["candidates"]
                self.assertEqual(section["positions"], self.theory["at"][i])
                self.assertEqual(meter["served"], n)
                self.assertEqual(meter.get("applications", 0), 0 if name == "missing" else n)
                self.assertEqual(meter.get("terminal_checks", 0), n if name == "expiry" else 0)
                if name == "cancel":
                    self.assertEqual(meter["items"], n)
                elif name != "expiry":
                    self.assertEqual(meter.get("items", 0), 0)
                else:
                    self.assertGreaterEqual(meter["late_ns"], 0)

    def test_matched(self):
        for key, previous in PATHS.items():
            row = self.actual["paired"][key+"_vs_paid"]
            outcome = self.previous["versus_paid"][previous]
            self.assertEqual(sum(n for k, n in row.items() if int(k) > 0), outcome["improved"])
            self.assertEqual(sum(n for k, n in row.items() if int(k) < 0), outcome["worse"])
            self.assertEqual(row["0"], outcome["same"])
        self.assertEqual(self.theory, analyze())
        self.assertEqual(self.actual["accepted_changes"], self.theory["individual"])
        self.assertEqual(self.theory["at"], [self.actual["arms"]["wait"][str(i)]["positions"]
                                             for i in (1, 2)])

    def test_selectivity(self):
        subset = load("subsets.json")
        self.assertEqual(subset, conditional(self.actual["accepted_changes"], 88))
        self.assertEqual(self.actual["selective"],
                         [{k: row[k] for k in ("active", "low", "high")} for row in subset])
        self.assertEqual(next(r["active"] for r in subset if r["low"] > 88), 75)
        self.assertEqual(next(r["active"] for r in subset if 20*r["better"] >= 19*r["total"]), 62)
        self.assertEqual(next(r["active"] for r in self.theory["random"]
                              if Fraction(r["low"]) > 88), 58)

    def test_small_subset(self):
        values = (-3, -3, 2, 4, 5, 6)
        for row in conditional(Counter(values), 3):
            sums = [sum(group) for group in combinations(values, row["active"])]
            self.assertEqual(sum(v > 3 for v in sums), row["better"])
            self.assertEqual(sums.count(3), row["ties"])


if __name__ == "__main__":
    unittest.main()
