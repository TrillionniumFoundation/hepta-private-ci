import unittest

from .recover import CASES
from .storage import MODES
from .summary import read, summary


class Reconciliation(unittest.TestCase):
    def test_service(self):
        values = summary()
        self.assertEqual(values, read("summary.json"))
        for mode, strategy in CASES:
            row = values[strategy][mode]
            self.assertEqual((row["events"], row["wrong"], row["trials"]), (5475, 809, 592))
            self.assertEqual(row["host_sender"], 360073)
            self.assertEqual(row["sender_reader"], 53908)
            self.assertEqual(row["host_sender_retries"], 0 if mode == "output" else 360)
            self.assertEqual(row["host_source_retry_bytes"], 60 if mode == "ram" else 0)
            self.assertEqual(row["reader"]["transactions"], 6666)
            self.assertEqual(row["sender"]["transactions"], 29922 if strategy == "separate" else 18294)
            self.assertEqual(row["host"]["transactions"], 11628*MODES.index(mode))
            self.assertEqual(row["restart_ns"]["count"], 12)

    def test_restart(self):
        raw = read("results.json")["synthetic"]
        for mode, strategy in CASES:
            row = raw[mode][strategy]
            for name, cut in row["cuts"].items():
                self.assertEqual(cut["source_required"], mode == "ram" or name == "before_admission")
                self.assertEqual(cut["served_from_host"], mode == "output" and name == "published")
            self.assertEqual(len(row["controls"]), 0 if mode == "ram" else 2)
            for check in row["controls"]:
                self.assertTrue(check["cleared"] and check["disabled"] and check["progress"] and check["version"])
