from fractions import Fraction as Q
from unittest import TestCase
from . import verify as v


class Dual(TestCase):
    def test_minimax(self):
        fee=[[1,0],[0,1],[0,0]]
        # No fixed lottery over a single deterministic mask dominates the fair lottery.
        lines=[v.line([0,1],[2],r) for r in zip(*fee)]
        support=dict(points=[["0",0],["1",0]],between=[0])
        self.assertEqual(v.verify(support,lines,fee,[True,True,False]),[None])

    def test_primal(self):
        fee=[[1,0],[1,0],[0,0]]
        lines=[v.line([0,1],[2],r) for r in zip(*fee)]
        support=dict(points=[["0",0],["1",0]],between=[0])
        self.assertEqual(v.verify(support,lines,fee,[True,True,False]),[[0,2]])

    def test_corners(self):
        costs=[Q(-2),Q(1),Q(0)]
        self.assertEqual(v.corners(costs,[[1,3],[2,7],[0,5]]),(-4000000,5000000))
