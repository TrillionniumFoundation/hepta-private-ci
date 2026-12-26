import json
import unittest

from .summary import HERE, summary


class Aggregates(unittest.TestCase):
    def test_aggregate(self):
        report = summary()
        self.assertEqual(report, json.loads((HERE/"summary.json").read_text()))
        for cohort, n in (("main", 4), ("other", 14)):
            data = report[cohort]["main"]
            self.assertEqual(data["D"]["tasks"], 37*n)
            self.assertEqual(data["raw"]["direct"], 37*n)
            self.assertEqual(data["LL"]["external"], 0)
            self.assertEqual(data["LAB"]["external"], n*86)
            self.assertEqual(data["unknown"]["wrong"], data["D"]["wrong"])
            self.assertEqual(data["unknown"]["cold"], data["D"]["cold"]+n)
