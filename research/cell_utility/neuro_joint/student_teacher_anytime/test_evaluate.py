from fractions import Fraction as F
from unittest import TestCase

from . import evaluate as e


class Score(TestCase):
    def test_deferred(self):
        codes = [(80,1,0),(124,0,0),(200,2,2)]
        margins = [("a",F(1,2),F(1,10)),("a",F(1,2),-F(1,10)),("b",F(1,2),F(0))]
        ledger = e.Summary()
        ledger.add(codes,margins,0,e.ANY)
        row = ledger.report()
        self.assertEqual(row["adopted"],2)
        self.assertEqual(row["error_panels"],1)
        self.assertEqual(row["times"]["unused"],52)
        self.assertEqual(row["times"]["reverted"],1)
        self.assertEqual(row["delta"],"0")
        self.assertEqual(row["times"]["within_gain"],"22/15")
        ledger = e.Summary()
        ledger.add(codes,margins,1,e.END)
        self.assertEqual(ledger.report()["nonpositive"],1)
        self.assertEqual(ledger.report()["worse"],0)

    def test_failure(self):
        self.assertRaises(ArithmeticError,e.decisions,(200,1,0),0)
        self.assertRaises(ArithmeticError,e.decisions,(0,2,0),1)
        self.assertRaises(ArithmeticError,e.decisions,(513,0,0),0)
