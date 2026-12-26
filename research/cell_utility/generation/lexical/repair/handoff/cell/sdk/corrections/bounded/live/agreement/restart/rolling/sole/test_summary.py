import unittest

from .summary import summary, read
from .recover import PREFIX


class Release(unittest.TestCase):
    def test_sums(self):
        values = summary()
        self.assertEqual(values, read("summary.json"))
        self.assertEqual(values["saved"]["transactions"], 5932)
        for name in ("duplicate", "sole"):
            totals = values[name]
            self.assertEqual((totals["events"], totals["wrong"], totals["inputs"]), (5475, 809, 11628))
            self.assertEqual((totals["host_sender"], totals["sender_reader"]), (360073, 53908))
            self.assertEqual(totals["transactions"], 36588 if name == "duplicate" else 30656)
            self.assertEqual(totals["host_sender_retries"], 360)
            self.assertEqual(totals["restart_ns"]["count"], 12)

    def test_boundary(self):
        decisions = read("results.json")["synthetic"]
        for name, row in decisions["cuts"]["sole"].items():
            self.assertEqual(tuple(row["prefix"]), PREFIX[name])
            other = decisions["cuts"]["duplicate"][name]
            for key in ("sent", "returned", "lower_sent", "lower_returned", "duplicate"):
                self.assertEqual(row[key], other[key])
        self.assertTrue(all(decisions["withdrawal"].values()))
        self.assertTrue(all(decisions["required"].values()))
