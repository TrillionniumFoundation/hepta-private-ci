import unittest
from .report import read
from .run import lock


class TestReuse(unittest.TestCase):
    def test_replay(self):
        output = read("results")
        self.assertEqual(output["source"], lock())
        rows = output["modes"]
        self.assertEqual(len(rows), 5)
        self.assertEqual(len({v["matrix"] for v in rows.values()}), 1)
        self.assertEqual(len({v["trace"] for v in rows.values()}), 1)
        self.assertEqual(rows["none"]["calls"], 4971)
        self.assertEqual(rows["none"]["scans"], 62108)
        self.assertEqual(rows["shared"]["distinct"], rows["independent"]["distinct"])
        self.assertEqual(rows["independent"]["calls"]-rows["shared"]["calls"],
                         rows["shared"]["distinct"]["both"])

    def test_ledgers(self):
        for k, row in read("results")["modes"].items():
            self.assertEqual(row["cache"]["segments"], 24 if k == "half" else 12)
            self.assertEqual(row["calls"], row["primary"]["misses"]+row["verifier"]["misses"]+252)
            self.assertEqual(row["incremental_calls"], row["calls"]-row["standalone"]["full"]["calls"])
            if k in ("shared", "half"):
                d = row["distinct"]
                self.assertEqual(d["union"]+d["both"], d["primary"]+d["verifier"])
                self.assertEqual(row["incremental_calls"], d["verifier"]-d["both"])
                self.assertEqual(d["union"]+252, row["calls"])
            for name, gain in row["advantage"].items():
                self.assertEqual(gain["extra_calls"], row["calls"]-row["standalone"][name]["calls"])
                self.assertEqual(gain["net_10000"], gain["gain"]*10000-1000*gain["extra_calls"]-45030)
        for key, reverse in (("time", 0), ("time_repeat", 1)):
            self.assertEqual(read(key)["reverse"], reverse)
