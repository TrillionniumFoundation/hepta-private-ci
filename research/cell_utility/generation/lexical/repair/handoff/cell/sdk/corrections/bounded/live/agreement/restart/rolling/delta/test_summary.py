import unittest

from ..engine import CUTS
from .state import NAMES
from .summary import summary, read


class Release(unittest.TestCase):
    def test_recomputed(self):
        values = summary()
        self.assertEqual(values, read("summary.json"))
        for row in values.values():
            self.assertEqual((row["trials"], row["events"], row["wrong"]), (592, 5475, 809))
            self.assertEqual(row["reader"]["transactions"], 6666)
            self.assertEqual(row["sender"]["transactions"], 29922)
            self.assertEqual(row["recovery_ns"]["count"], 12)
            self.assertGreater(row["db_wchar"], 0)
        self.assertEqual(values["compact"]["reader"]["columns"], 14*6666)
        self.assertLess(values["delta"]["reader"]["columns"], 14*6666)
        self.assertEqual(values["compact"]["reader"]["ack"], values["delta"]["reader"]["ack"])

    def test_synthetic(self):
        data = read("results.json")["synthetic"]
        self.assertEqual(set(data), set(NAMES))
        for result in data.values():
            actions = result["cuts"]
            self.assertEqual(set(actions), set(CUTS))
            for fault in CUTS:
                self.assertEqual(actions[fault]["duplicate"], int(fault in ("reader_ack", "end_receipt")))
            checks = result["controls"]
            self.assertTrue(all(checks["refused"].values()))
            self.assertGreater(checks["partial"]["reader_body"], 0)
            for field in ("tail", "reader_body", "checkpoint"):
                self.assertEqual(checks["cleared"][field], 0)
