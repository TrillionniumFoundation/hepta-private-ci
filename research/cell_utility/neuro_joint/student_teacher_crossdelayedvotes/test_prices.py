import unittest
import numpy as np
from fractions import Fraction as F
from .prices import interval,unite,solve_basis,optimize,SILENCE


class Prices(unittest.TestCase):
    def test_endpoint(self):
        self.assertEqual(interval([1,-1],[2,-1]),(1,2,False))
        self.assertIsNone(interval([1,-1],[1,-1]))
        self.assertEqual(interval([0],[1]),(0,None,True))
        self.assertEqual(interval([-3],[0]),(0,None,False))
        self.assertIsNone(interval([0],[0]))
        self.assertEqual(unite([(F(0),F(1),True),(F(1),F(2),False)]),
                         [["0","1",True],["1","2",False]])
        self.assertEqual(unite([(F(0),F(1),True),(F(0),None,False)]),[["0",None,True]])

    def test_exact(self):
        self.assertEqual(solve_basis([[1,1],[1,-1]],[3,2]),[F(5,2),F(1,2)])
        self.assertIsNone(solve_basis([[1],[1]],[2,3]))
        costs=np.zeros((2,6),dtype=np.int64)
        costs[:,0]=[3,-1]
        low,rates,high,weights=optimize(costs,np.array([7,0]),[(0,SILENCE),(1,3)])
        self.assertEqual((low,high,rates[0]),(F(7,4),)*3)
        self.assertEqual(sum(F(w) for _,_,w in weights),1)
