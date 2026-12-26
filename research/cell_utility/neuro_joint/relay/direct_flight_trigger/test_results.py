import unittest
from ..direct_flight.simulator import digest
from .report import read
from .run import lock


class NativeResults(unittest.TestCase):
    def test_replay(self):
        result = read("results")
        source = read("source")
        self.assertEqual(result["source"], lock(source["build"]))
        self.assertEqual(result["fixtures"]["total"], 204)
        from ..direct_flight_retry.report import read as prior
        selected = prior("selection")
        self.assertEqual(result["selection"], digest(selected))
        for role in ("original", "exchanged"):
            self.assertEqual(result[role]["frames"], 7*576)
            self.assertEqual(result[role]["trace"], digest(selected[role]["observed"]["panels"]["4"][0]))

    def test_timings(self):
        for name in ("time", "time_repeat"):
            record = read(name)
            for role in ("original", "exchanged"):
                warm = record[role]["warm"]
                self.assertEqual(warm["count"], 7*576)
                self.assertEqual(warm["input_bytes"], warm["count"]*264)
                self.assertEqual(warm["output_bytes"], warm["count"]*64)
                for method, times in warm["samples"].items():
                    self.assertEqual(len(times), 9)
                    self.assertEqual(warm["medians"][method], [sorted(v)[4] for v in zip(*times)])
