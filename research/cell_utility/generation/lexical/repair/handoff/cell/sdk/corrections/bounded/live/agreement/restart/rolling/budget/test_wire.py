import unittest

from .wire import audit, read


class SeparateReports(unittest.TestCase):
    def test_reconcile(self):
        observed = audit()
        self.assertEqual(observed, read("wire.json"))
        original = read("summary.json")["total"]
        for part, row in observed.items():
            for key, value in original[part+"_wire"].items():
                self.assertEqual(value, row["observed_application"][key]+row["shutdown"].get(key, 0))
