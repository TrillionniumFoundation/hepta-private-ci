import unittest

from .summary import load, summary


class Released(unittest.TestCase):
    def test_reconciliation(self):
        report = summary()
        self.assertEqual(load("summary.json"), report)
        self.assertEqual(report["all_short"]["untriggered"], [])
        self.assertEqual(report["all_short"]["consumed"], report["main"]["consumed"]+report["other"]["consumed"])
        self.assertEqual(sum(report["all_short"]["interrupted"].values()), 18)
        self.assertEqual(report["long"]["consumed"], load("../../results.json")["gpt"]["1"]["preview"]["events"])
        self.assertEqual(report["synthetic"]["duplicate_rpc"], 3)
        self.assertEqual(report["synthetic"]["committed_before_ack"], 1)
