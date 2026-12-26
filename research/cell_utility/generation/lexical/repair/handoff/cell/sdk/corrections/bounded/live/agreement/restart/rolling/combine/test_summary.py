import unittest

from .sender import CASES, CUTS
from .summary import read, summary


class Release(unittest.TestCase):
    def test_statistics(self):
        values = summary()
        self.assertEqual(values, read("summary.json"))
        for size, mode in CASES:
            group = values[str(size)]
            row = group[mode]
            self.assertEqual((row["events"], row["wrong"], row["inputs"]), (5475, 809, 11628))
            self.assertEqual(row["transactions"], 24960 if mode == "combined" else 36588)
            self.assertEqual(row["logical"], 371948)
            self.assertEqual(row["restart_ns"]["count"], 12)
            self.assertEqual(group["saved"]["transactions"], 11628)
            for name, result in group["saved"]["groups"].items():
                self.assertEqual(result["tx"], result["count"], name)

    def test_cuts(self):
        raw = read("results.json")["synthetic"]
        for size, mode in CASES:
            group = raw[str(size)][mode]
            self.assertTrue(all(group["controls"]["refused"].values()))
            cuts = group["cuts"]
            self.assertEqual(set(cuts), set(CUTS))
            self.assertEqual(cuts["before_commit"]["duplicate"], int(mode == "combined"))
            self.assertEqual(cuts["before_local"]["saved"], int(mode != "combined"))
            self.assertEqual(cuts["first_ack"]["duplicate"], 0)
            self.assertEqual(cuts["second_staged"]["duplicate"], 1)
            self.assertEqual(cuts["second_staged"]["reused"], 2)
            self.assertEqual((cuts["after_output"]["sent"], cuts["after_commit"]["sent"]), (0, 0))
