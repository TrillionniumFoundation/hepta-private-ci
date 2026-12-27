import unittest
import numpy as np
from fractions import Fraction as F
from .common import weighted, common


class Common(unittest.TestCase):
    def test_price_support(self):
        cost=np.zeros((4,6),dtype=np.int64)
        cost[:,0]=[3,-1,3,-1]
        for p in (F(0),F(3,7),F(1)):
            cap,weights,support,rates=weighted(cost,np.array([7,0,7,0]),np.array([0,0,1,1]),p)
            self.assertEqual(cap,F(7,4))
            self.assertEqual(sum(v for j,v in weights if j<2),p)
            self.assertEqual(support,[F(7,4),F(7,4)])
            self.assertEqual(rates[0],F(7,4))

    def test_common_directions(self):
        rows=[[[x]+[0]*7 for x in scores] for scores in ([3,-4,0],[-4,3,0])]
        report=common(rows,[0,1],[2])
        self.assertEqual(report["upper"],"-1/2")
        self.assertEqual(report["forward"],"1/2")
