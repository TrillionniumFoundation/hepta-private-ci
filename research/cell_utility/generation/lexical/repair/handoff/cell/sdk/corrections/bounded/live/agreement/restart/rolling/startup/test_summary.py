import unittest

from .start import CASES
from .summary import summary, read, PAIRS


class Timing(unittest.TestCase):
    def test_measurements(self):
        values = summary()
        self.assertEqual(values, read("summary.json"))
        for name, (a, b) in PAIRS.items():
            pair = values["paired"][name]
            self.assertEqual(pair["elapsed"]["n"], 24)
            self.assertEqual(pair["units"], 12)
            left, right = (values["overall"][s]["elapsed_ns"]["total"] for s in (a, b))
            self.assertEqual(pair["elapsed"]["total"], left-right)
        for case in CASES:
            row = values["overall"][case]
            self.assertEqual(row["ready_bytes"]["total"], 24*78)
            self.assertEqual(row["new_transactions"]["total"], 56)
            self.assertEqual(row["extra_check_ns"]["total"] == 0, case.startswith("once"))

    def test_all_cuts(self):
        data = read("results.json")["synthetic"]
        self.assertEqual(len(data["cuts"]), 9)
        for case in CASES:
            bad = data["invalid"][case]
            self.assertEqual(len(bad["refused"]), 9)
            self.assertTrue(all(bad["refused"].values()))
            self.assertTrue(all(bad["stopped"].values()))
            self.assertTrue(data["cuts"]["second_staged"][case]["blocked"])
            self.assertEqual(data["cuts"]["second_staged"][case]["duplicate"], 1)
