import unittest
import numpy as np
from .margin import solve, exact, apply, F


class TestMargins(unittest.TestCase):
    def test_rational_common(self):
        pair=np.array([[[4,-1]],[[-2,1]]])
        for flag in (False,True):
            self.assertEqual(solve(pair,flag)[:2],["1/3","1/3"])
            self.assertEqual(solve(pair[:1],flag)[:2],["4","4"])

    def test_no_loss(self):
        pair=np.array([[[-2,1],[5,-1]]])
        self.assertEqual(solve(pair,True)[:2],["3/2","3/2"])
        self.assertEqual(solve(pair,False)[:2],["3","3"])

    def test_guard(self):
        result=exact(np.array([[3,0]]),np.array([[-2,1],[5,-1]]),
                     [F(1),F(0)],[F(1)],[F(0),F(0)])
        self.assertEqual(result[:2],["0","3"])
        with self.assertRaises(ValueError):
            solve(np.array([[[-2**63,0]]]),False)

    def test_zero(self):
        self.assertEqual(solve(np.zeros((2,4,5),dtype=int),True)[:2],["0","0"])

    def test_wide(self):
        n=2**85+7
        result,den=apply(np.array([[2,-3]]),[F(1,n),F(1)])
        self.assertEqual((result[0],den),(2-3*n,n))
