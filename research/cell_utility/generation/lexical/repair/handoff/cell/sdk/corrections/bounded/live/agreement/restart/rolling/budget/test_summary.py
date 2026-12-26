import unittest

from .replay import MAX_NS, GRACE_NS, REPEATS
from .summary import summary, read


class Charges(unittest.TestCase):
    def test_each_target(self):
        values = summary()
        self.assertEqual(values, read("summary.json"))
        self.assertEqual(values["total"]["n"], 54)
        for arm, data in read("results.json")["runs"].items():
            for budget, rows in data.items():
                self.assertEqual(len(rows), REPEATS)
                for row in rows:
                    self.assertEqual(row["available_ns"], max(row["remaining_ns"]-GRACE_NS, 0))
                    self.assertEqual(row["exceeded_ns"], max(row["elapsed_ns"]-MAX_NS, 0))
                    self.assertEqual(row["timely"], row["received"] and row["elapsed_ns"] <= MAX_NS)
                    self.assertGreaterEqual(row["full_ns"], row["charged_ns"])
                    self.assertEqual(row["charged_ns"], row["elapsed_ns"]+row["setup_ns"])
                    if row["received"]:
                        self.assertEqual(row["last"], "done")
                    if row["retry"]:
                        self.assertFalse(row["first"]["reply_seen"])
                        self.assertGreater(row["available_ns"], 0)
                        self.assertFalse(row["retry"]["reader_exited"])
                        if row["retry"]["reply_seen"]:
                            self.assertEqual(row["retry"]["reused"], row["stage"] == "consumed")
                    if arm != "reader_exit":
                        self.assertFalse(row["first"]["reader_exited"])
