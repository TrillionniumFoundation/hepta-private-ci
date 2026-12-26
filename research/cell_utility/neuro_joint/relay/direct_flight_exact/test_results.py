import unittest
from .run import lock
from .report import read


class PublishedExact(unittest.TestCase):
    def test_calendars(self):
        output = read("results")
        self.assertEqual(output["source"], lock())
        for panel in ("original", "exchanged"):
            table = output[panel]["comparison"]
            self.assertEqual(len(table["profiles"]), 17)
            for j, v in enumerate(table["profiles"], start=-1):
                self.assertEqual(v["order"], j)
                self.assertEqual(v["witness"], sum(d[0] for d in v["days"]))
                self.assertEqual(v["lower"], sum(d[1] for d in v["days"]))
                self.assertEqual(v["upper"], sum(d[2] for d in v["days"]))
                self.assertLessEqual(v["witness"], v["lower"])
                self.assertLessEqual(v["lower"], v["upper"])
                self.assertLessEqual(v["upper"], v["old_upper"])
                self.assertEqual(len(v["records"]["per_peer"]), 17)
                self.assertEqual(len(v["records"]["local"]), 17)
                for local, retained in zip(v["records"]["local"], v["records"]["per_peer"], strict=True):
                    if local is not None:
                        self.assertIsNotNone(retained)
                if not v["truncated"]:
                    self.assertEqual(v["lower"], v["upper"])
                    self.assertGreaterEqual(v["optimal_paths"], v["minimum_paths"])
                    self.assertGreaterEqual(v["minimum_paths"], 1)
                    self.assertEqual(v["withheld"] == 0, v["lower"] == v["witness"])
                    self.assertEqual(v["withheld"], sum(d[3] for d in v["days"]))
