import unittest

from .summary import read, summary


class Aggregates(unittest.TestCase):
    def test_all(self):
        totals = summary()
        self.assertEqual(totals, read("summary.json"))
        for panel, n in (("main", 4), ("other", 14)):
            for schedule, cases in totals[panel].items():
                if schedule != "batch":
                    self.assertEqual(cases["raw"]["packets"], n*dict(task=37, trial=148, archive=1)[schedule])
                for name in ("KT", "KTLL"):
                    self.assertEqual(cases[name]["wrong"], cases["a"+name]["wrong"])
