from pathlib import Path
import unittest

from ..main24.run import pin
from ..evaluate import read


class Outcomes(unittest.TestCase):
    def test_archive(self):
        folder = Path(__file__).parent
        lock,report = read(folder,"choices.json"),read(folder,"results.json")
        self.assertEqual(report["choices"],pin((folder/"choices.json").read_bytes()))
        for k,v in lock["source"].items():
            self.assertEqual(pin((folder/k).read_bytes()),v)
        self.assertEqual(lock["overlap"],dict(common=0,extra=32672,previous=656,unique=4096))
        self.assertEqual(lock["earlier_cross_overlap"],0)
        self.assertEqual(lock["tree_counts"]["primary"],0)
        self.assertEqual(lock["tree_counts"]["free"],538)
        self.assertEqual(report["coverage"]["free"]["violation_cut"],51)
        self.assertEqual(report["coverage"]["primary"],{})
        self.assertFalse(report["passed"])
        for mode,r in report["law"].items():
            for v in ("","_cut"):
                self.assertEqual(r["values"]["parent"+v],r["values"]["primary"+v])
                self.assertEqual(r["changes"]["primary"+v]["paired"],[0,0])
                change = r["changes"]["free"+v]
                self.assertEqual(change["counts"]["changed"],69 if v else 538)
                self.assertEqual(change["checks"]["mean"],mode=="learned" or not v)
