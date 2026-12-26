import unittest

from .summary import load, summary


class Released(unittest.TestCase):
    def test_cost_and_delay(self):
        data = summary()
        self.assertEqual(load("summary.json"), data)
        for name, size in (("main", 4), ("other", 14)):
            for width, group in data[name].items():
                row = group["preview"]
                self.assertEqual(row["forward"]+row["backward"], row["total"])
                self.assertEqual(row["fees"]["catalogue"]+row["fees"]["catalogue_ack"], 136*size)
                self.assertGreaterEqual(row["total"], 200*size+row["events"]+2*row["delivered"]
                                        +row["partial"]+row["fees"]["preview"])
                self.assertLessEqual(row["p95_wait"], int(width)-1)
                self.assertEqual(sum(row["waits"]), row["events"])
