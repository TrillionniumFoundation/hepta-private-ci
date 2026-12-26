import unittest

from .metrics import FIELDS, assessment, summarize
from .report import read
from .run import lock


class DelayResults(unittest.TestCase):
    def test_replay(self):
        r = read("results")
        self.assertEqual(r["source"], lock())
        exp = r["experiment"]
        self.assertEqual(tuple(exp["fields"]), FIELDS)
        self.assertEqual(exp["seeds"], list(range(-1, 16)))
        rows = [{k: dict(zip(FIELDS, v, strict=True)) for k, v in row.items()} for row in exp["assignment_rows"]]
        self.assertEqual(len(rows), 17)
        self.assertEqual(assessment(rows), exp["tests"])
        self.assertEqual(summarize(rows), exp["summary"])
        self.assertEqual(rows[0]["global_1"]["wire"], 48110)
        self.assertEqual(rows[0]["private"]["cheap"], 3261)
        for row in rows:
            self.assertEqual(len(row), 34)
            self.assertEqual(row["global_1"]["cheap"], 3278)
            for name, detail in row.items():
                steps = 576//int(name.split("_")[-1]) if "_" in name else 0
                self.assertEqual(detail["wire"], 3080+steps*70+detail["up"]+detail["down"])
                self.assertEqual(detail["net_10000"], 10000*detail["delta"]-detail["wire"]+3080)
                self.assertEqual(detail["raw_harmed"]+detail["fee_only"], detail["net_harmed"])
                self.assertGreaterEqual(detail["terminal"], int(bool(steps))*70)

    def test_choices(self):
        graph = read("results")["experiment"]["group_choices"]
        self.assertEqual(len(graph), 8)
        for sequence in graph.values():
            self.assertEqual(len(sequence), 17)
            for row in sequence:
                self.assertEqual(len(row), 11)
                self.assertTrue(all(0 <= i < 35 for i in row))
        for i, name in enumerate(("time", "time_repeat")):
            self.assertEqual(read(name)["reverse"], i)
