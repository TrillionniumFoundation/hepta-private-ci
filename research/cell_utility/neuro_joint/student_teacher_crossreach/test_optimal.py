"""Tiny exact optima with signed effects and incompatible task payoffs."""
from fractions import Fraction as F
import numpy as np
import unittest
from .optimal import certificate,weighted,solve_equal,shrink


def case(a,cap):
    matrix = np.array(a,dtype=np.int64)
    table = matrix,np.full(len(a),8),np.zeros((4,len(cap)),dtype=np.int64)
    return certificate(table,weighted(table),np.array(cap,dtype=np.int64))


class Rational(unittest.TestCase):
    def test_mixed(self):
        # Retain 1/2 first and all second to protect task 2.
        row,proof = case([[4,0],[-2,1]],[1,1])
        self.assertEqual(row[3],F(2,468*16))
        self.assertEqual(row[4],row[3])
        self.assertEqual(row[5],"rational")
        self.assertEqual(proof["policy"][0][1],"1/2")

    def test_chain(self):
        row,proof = case([[4,0,0],[-1,1,0],[0,-1,1],[0,0,-1]],[4,4,4])
        self.assertEqual(proof["cuts"],[1,1,1])
        self.assertEqual(row[4],0)
        self.assertGreater(row[1],0)

    def test_empty(self):
        row,proof=case([[-1,1],[1,2]],[0,0])
        self.assertEqual(row[:5],(0,)*5)

    def test_no_balance(self):
        row,_=case([[-2,1],[1,-2]],[3,5])
        self.assertEqual(row[3],0)
        self.assertEqual(row[4],0)

    def test_reconstruction(self):
        self.assertIsNone(solve_equal([[1,1],[2,2]],[1,2]))
        self.assertIsNone(solve_equal([[1],[2]],[1,3]))
        self.assertEqual(solve_equal([[2,1],[0,2]],[1,1]),[F(1,4),F(1,2)])
