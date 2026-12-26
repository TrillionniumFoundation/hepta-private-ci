from unittest import TestCase
from .verify import data,verify


class Measurement(TestCase):
    def test_replay(self):
        self.assertEqual(verify(),data("prices"))
        rows=data("results")["report"]
        for k,v in rows.items():
            if k=="bad_truth":
                self.assertTrue(v["invalid"])
                self.assertEqual(v["test"],[1]*6)
                self.assertEqual(v["direct"],[0]*6)
            else:
                self.assertFalse(v["invalid"])
                self.assertEqual(v["direct"],v["test"])
        self.assertEqual(sorted(k for k,r in rows.items() if r["additional"]),["constant","opposite"])
        self.assertEqual(rows["strong"]["paid"],15523)
        self.assertEqual(rows["weak"]["direct_reads"],640)
