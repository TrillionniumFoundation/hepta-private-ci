import unittest

from .summary import load, summary


class Release(unittest.TestCase):
    def test_rollups(self):
        report = summary()
        self.assertEqual(report, load("summary.json"))
        for k, stats in report["combined"].items():
            self.assertEqual(stats["trials"], 4*148)
            self.assertEqual(stats["events"], 5475)
            self.assertEqual(stats["wrong"], 809)
            self.assertEqual(stats["sender"]["snapshots"], 4*(148//int(k)) if k != "0" else 0)
        checks = load("results.json")["synthetic"]
        self.assertTrue(all(checks["controls"]["refused"].values()))
        self.assertEqual(checks["cuts"]["after_commit"]["redispatched"], 0)
