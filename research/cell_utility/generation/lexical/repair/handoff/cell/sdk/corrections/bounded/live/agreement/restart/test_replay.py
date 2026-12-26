import unittest

from .engine import FAULTS
from .replay import compare, sample, withdrawal


class Records(unittest.TestCase):
    def test_synthetic(self):
        report, _ = compare(sample(), FAULTS)
        self.assertEqual(report["none"]["final"]["consumed"], 9)
        for fault in FAULTS:
            self.assertTrue(report[fault]["restart"]["version_refused"])
            self.assertTrue(report[fault]["terminal_repeat"])
        self.assertEqual(report["after"]["restart"]["before"]["consumed"], 9)
        self.assertEqual(report["after"]["restart"]["before"]["confirmed"], 8)

    def test_empty(self):
        report, _ = compare((((), (), ()),), ("before",))
        self.assertIsNone(report["before"]["restart"])
        self.assertEqual(report["before"]["final"]["consumed"], 0)

    def test_revoke(self):
        report = withdrawal()
        self.assertEqual(report["opens_refused"], 2)
        self.assertEqual(report["post"]["reader_blobs"], 0)
