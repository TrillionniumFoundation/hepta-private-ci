import unittest

from .summary import load, summary


class Published(unittest.TestCase):
    def test_release(self):
        data = summary()
        self.assertEqual(data, load("summary.json"))
        for name, n in (("main", 4), ("other", 14)):
            for width in ("1", "2", "4", "8"):
                for report in data[name][width].values():
                    self.assertEqual(len(report["archive_saved"]), n)
                    self.assertEqual(report["live_wrong"], report["actual_wrong"])
        self.assertEqual(data["faults"]["before"], data["faults"]["after"])
        self.assertEqual(data["faults"]["finish"]["status"], "end_unconfirmed")
