import unittest
from fractions import Fraction as F
from .score import decision, ceiling, transfer


class Fees(unittest.TestCase):
    def test_empty_is_billed(self):
        selected=[dict(requests=9,demand=5,matched=8,scan=27,bytes=20,peak_bytes=10,
                       calls=3,empty=2,labels=1)]*2
        fees=transfer(selected,"demand")
        self.assertEqual(fees,(2,28,54,40,10,6,4))
        self.assertEqual(ceiling([0,0,0,0,1,2,5],fees)[-3:],(7,F(1,4),F(7,40)))
        self.assertEqual(transfer(selected,"matched")[1],34)

    def test_ties_fail(self):
        bank=[[0]*11 for _ in range(28)]
        bank[26][0]=F(1,10)
        self.assertTrue(decision(bank,1,0,0)[-1])
        self.assertFalse(decision(bank,1,0,F(1,10))[-1])
        self.assertFalse(decision(bank,1,F(1,10),0)[-1])
        bank[26][10]=1
        self.assertFalse(decision(bank,1,0,0)[-1])
