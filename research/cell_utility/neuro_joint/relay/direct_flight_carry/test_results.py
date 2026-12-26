import unittest
from .run import digest, lock
from .report import read
from .experiment import METHODS, summarize


class Recorded(unittest.TestCase):
    def test_record(self):
        x, old = read("results"), read("../direct_flight_witness/selection")
        self.assertEqual(x["source"], lock())
        self.assertEqual(x["selection"], digest(old))
        for name in ("original", "exchanged"):
            data, prior = x[name]["observed"], old[name]["observed"]
            self.assertEqual(x[name]["score"], summarize(data, prior))
            self.assertEqual(data["replay_calls"], prior["replay_calls"])
            self.assertEqual(data["replay_scans"], prior["replay_scans"])
            self.assertEqual(len(data["panels"]), 17)
            for panel, previous in zip(data["panels"], prior["panels"], strict=True):
                self.assertEqual(set(panel), set(METHODS))
                for kind, row in panel.items():
                    profile = kind.split("_")[-1]
                    self.assertEqual(row[-2], 3080+sum(row[:2]))
                    self.assertEqual(row[-1], 9000*previous["views"][profile][1]-sum(row[2:4]))
                    if kind.startswith("count"):
                        self.assertEqual(row[-1], previous["views"][profile][5])
                    if kind.startswith("omit"):
                        self.assertLessEqual(sum(row[2:4]), 6*row[5])
                        baseline = panel["count_"+profile]
                        self.assertGreaterEqual(baseline[-2]-row[-2], 1848)
                        self.assertEqual(row[-1]-baseline[-1], baseline[-2]-row[-2])
                self.assertEqual(panel["local"][2:8], [0]*6)
            for n, run in enumerate(("time", "time_repeat")):
                clock = read(run)
                self.assertEqual(clock["reverse"], n)
                self.assertEqual(set(clock[name]["cycles"]), set(METHODS))
