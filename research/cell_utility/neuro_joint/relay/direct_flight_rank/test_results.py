import unittest
from .report import read
from .run import lock, RUNS
from .rank import OPTIONS, TOTAL
from .workers import generate, MODES
from .audit import reference


class PublishedRank(unittest.TestCase):
    def test_link_totals(self):
        result = read("results")
        self.assertEqual(result["source"], lock())
        self.assertEqual(result["codebook"], list(map(list, OPTIONS)))
        self.assertEqual(result["short_masks"], TOTAL[1]+TOTAL[2])
        state, expected = reference(*generate())
        for mode in MODES:
            row = result["ledger"][mode]
            self.assertEqual(row["tables"], state)
            self.assertEqual(row["links"], expected[mode])
            self.assertEqual(row["confirmed"], 7*(2*576+4))
            self.assertEqual(row["total"], row["up"]+row["down"]+3080)
            self.assertEqual([row["up"], row["down"]], list(map(sum, zip(*row["links"], strict=True))))

    def test_clocks(self):
        for i, name in enumerate(("time", "time_repeat")):
            samples = read(name)
            self.assertEqual(samples["reverse"], i)
            self.assertEqual(set(samples["runs"]), set(RUNS))
            for process in samples["runs"].values():
                self.assertEqual(len(process["rounds"]), 8)
                self.assertEqual(process["cpu_data"], sum(v[1] for v in process["endpoint_data"]))
                launch = process["launch"]
                self.assertLessEqual(launch["socketpairs"][0], launch["forked"][0])
                self.assertLessEqual(launch["forked"][0], launch["closed"][0])
                self.assertLessEqual(launch["closed"][0], launch["through_reporting"][0])
                for row in process["rounds"]:
                    self.assertEqual(row, sorted(row))
