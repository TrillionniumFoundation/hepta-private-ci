from unittest import TestCase
from fractions import Fraction as F
from .mix import zero,rays,determinant,clip


class Mixture(TestCase):
    def test_hull(self):
        v=[[[5],[-1],[0]],[[-3],[4],[0]]]
        answer=zero(v,[0,1],[2])
        self.assertEqual(answer["value"],"17/13")
        self.assertEqual(dict(answer["strategy"]),{0:"5/13",1:"8/13"})

    def test_hidden_interior(self):
        v=[[[3,0,0],[2,0,3],[3,0,3],[0,0,0]],
           [[-1,0,0],[3,0,3],[0,0,0],[0,0,0]]]
        self.assertLess(F(zero(v,[0,1],[2,3])["value"]),0)
        witness=rays(v,[0,1],[2,3],0)
        self.assertEqual(witness["solution"],["1/2",0,1,"1/2","1/4"])
        self.assertEqual(determinant((0,3),(-1,0),(-1,0),(3,-3),F(0),F(1)),(F(5,4),F(1,2)))
        self.assertIsNone(clip(F(0),F(1),(-1,1)))

    def test_tie(self):
        v=[[[1,0,0],[-1,0,0],[0,0,0]],[[-1,0,0],[1,0,0],[0,0,0]]]
        self.assertEqual(zero(v,[0,1],[2])["value"],"0")
        result=rays(v,[0,1],[2],0)
        self.assertIsNone(result["solution"])
        self.assertEqual(result["max_det"],"0")
