"""Exact thresholds and task weighting before reading the recorded labels."""
from fractions import Fraction as F
import unittest
import numpy as np
from .utility import compact, deadlines, cell


class Math(unittest.TestCase):
    def test_aggregation(self):
        x = np.zeros((2,9,4,7), dtype=np.int64)
        x[0,:,2,0] = [156]*3+[78]*6
        x[1,:,1,0] = [312]*3+[156]*6
        for j in (2,4,6):
            x[:,:,:,j] = x[:,:,:,0]
        for stage in (3,5):
            t = cell(x,stage)
            self.assertEqual(t["cold"][0], F(3,2))
            self.assertEqual(t["cold"][8], 1)
            self.assertEqual(t["choices"][0][0], F(3,2))
            self.assertEqual(t["choices"][-1][0], 0)

    def test_disjoint(self):
        self.assertEqual([compact(2,s) for s in (3,5)], [1,2])
        self.assertEqual([compact(33,s) for s in (3,5)], [5,33])

    def test_silent_and_strict(self):
        self.assertEqual(deadlines(F(2),F(1,2),F(1),F(1),[1],[3]),(F(2),True,True,F(1,3)))
        for score,task,rate in ((F(1),[1],F(1,2)),(F(2),[0],F(1,2)),(F(2),[2],F(1))):
            self.assertFalse(deadlines(score,rate,F(1),F(1),task,[1])[2])
