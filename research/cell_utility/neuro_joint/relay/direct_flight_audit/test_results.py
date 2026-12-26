import unittest

from .report import read
from .run import lock
from .verify import verify


class AuditResults(unittest.TestCase):
    def test_deployed(self):
        full = read("audit")
        self.assertEqual(full["source"], lock())
        self.assertEqual(read("source"), lock())
        result = full["result"]
        self.assertEqual(result["setup"], dict(calls=252, scans=4045))
        self.assertEqual(result["serving"], dict(calls=4608, scans=56772))
        self.assertEqual(result["data"][255][3], 48110)
        self.assertEqual(result["data"][255][0]-result["data"][0][0], 38)
        self.assertEqual(result["data"][255][0]-result["data"][256][0], 17)
        self.assertEqual(len(result["data"]), 257)
        self.assertEqual(sum(d["unresolved"] for d in result["days"].values()), result["unresolved"])
        extra = result["extra"]
        self.assertEqual(sum(d["extra"] for d in result["days"].values()), extra["all"]["calls"])
        self.assertEqual(extra["frozen"]["calls"], result["data"][255][4])
        self.assertLessEqual(extra["private"]["calls"], extra["all"]["calls"])
        self.assertLessEqual(extra["coalitions"]["calls"], extra["all"]["calls"])

    def test_comparison(self):
        verified = read("verification")
        self.assertEqual(verified, verify())
        self.assertTrue(verified["exact"])
        self.assertEqual(verified["calls"]+verified["saved_calls"], 9468)
        self.assertEqual(verified["scans"]+verified["saved_scans"], 81913)
        for key in ("time", "time_repeat"):
            timers = read(key)
            self.assertGreater(timers["total"][1], timers["bitsets"][1])
