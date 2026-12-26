"""Exact arithmetic on anonymous aggregates only."""
import json
from pathlib import Path
import unittest


class Results(unittest.TestCase):
    def setUp(self):
        here = Path(__file__).resolve().parent
        self.results = json.loads((here/"results.json").read_text())
        self.fixed = json.loads((here/"panel.json").read_text())
        self.history = json.loads((here/"history.json").read_text())

    def test_sets(self):
        self.assertEqual(self.history["trials"], self.history["same_tasks"]*18*4)
        for tag in self.history["releases"].values():
            self.assertEqual(tag, dict(count=18, shared_archives=18, same_full=True))
        self.assertEqual(self.fixed["size_histogram"], {"3": 2, "8": 8})
        self.assertEqual(self.fixed["remaining"][-1], 70)
        for group, n in (("train", 74), ("earlier", 40), ("transfer", 70)):
            row = self.results["semantics"][group]
            self.assertEqual(row["tasks"], n)
            self.assertEqual(row["tasks"], sum(row["set_sizes"].values()))
            self.assertEqual(row["assistant"]+row["user"]+row["other"], row["actions"])

    def test_accounting(self):
        results = self.results
        supported = 70-results["checks"]["unsupported"]
        self.assertEqual(results["unchanged"], 20*supported)
        self.assertEqual(results["sent"], 1+sum(v["sent"] for v in results["links"].values()))
        self.assertEqual(results["received"], 1+140+sum(v["received"] for v in results["links"].values()))
        for k, count in results["checks"].items():
            if k != "unsupported":
                self.assertEqual(count, supported)
        for k, row in results["operations"].items():
            calls = row.get("entered", 0)
            self.assertEqual(row["tasks"], 70)
            self.assertEqual(calls, row.get("approved", 0))
            self.assertEqual(calls, results["calls"].get(k, 0))
            self.assertEqual(row.get("interruptions", 0), calls+row.get("denied", 0))
            if k in ("none", "deny"):
                self.assertEqual(calls, 0)

    def test_sums(self):
        data = self.results["parts"]
        for part, scale in (("all", 70), ("speed", 64), ("service", 6), ("group", 240)):
            self.assertEqual(data[part]["weight"], scale)
            for goal, totals in data[part]["totals"].items():
                for k, row in totals.items():
                    self.assertEqual(3332*row["hits"]+row["sum_f"], row["utility"])
                    both, gain, loss, neither = data[part]["versus_raw"][goal][k]
                    self.assertEqual(both+gain, row["hits"])
                    self.assertEqual(both+loss, totals["raw"]["hits"])
                    self.assertEqual(both+gain+loss+neither, scale)
                    if k in data[part]["ceiling"]:
                        for metric in ("hits", "utility"):
                            self.assertLessEqual(row[metric], data[part]["ceiling"][k][metric])
                    if part in ("all", "group"):
                        for metric, val in row.items():
                            a = data["speed"]["totals"][goal][k][metric]
                            b = data["service"]["totals"][goal][k][metric]
                            self.assertEqual(val, a+b if part == "all" else 3*a+8*b)
        for metric in ("utility", "hits"):
            self.assertEqual(sum(n for k, n in self.results["ur_groups"].items() if k.startswith(metric)), 10)

    def test_binary_limit(self):
        audit = json.loads(Path(__file__).with_name("audit.json").read_text())
        self.assertEqual(audit["distinct_sets"], [audit["sets_in_all"]]*3)
        self.assertEqual(audit["speed_counts"], [16]*4)
        row = self.results["parts"]["all"]["totals"]["utility"]["joint"]
        self.assertEqual(audit["one_bit_hits_bound"], row["hits"])
        self.assertEqual(audit["one_bit_utility_bound"], row["utility"])
