from fractions import Fraction as F
from itertools import combinations,product
import unittest
from . import hull as u


class Exact(unittest.TestCase):
    def test_knots(self):
        curves = [(F(1),F(0)),(F(0),F(2)),(F(-1),F(4)),(F(-2),F(4))]
        self.assertEqual(u.knots(curves,F(0),F(1)),[F(0),F(1,2),F(1)])

    def test_mixed(self):
        points = [(0,F(1),F(0)),(1,F(0),F(2))]
        answer = u.crossing(points)
        self.assertEqual(answer["margin"],F(2,3))
        self.assertEqual(answer["weight_air"],F(2,3))
        self.assertEqual(answer["pure"],F(0))
        self.assertIsNone(u.feasible(points))

    def test_exhaustive(self):
        for points in combinations(product(map(F,range(-2,3)),repeat=2),3):
            cloud = [(i,x,y) for i,(x,y) in enumerate(points)]
            best = max(min(x,y) for x,y in points)
            for (a,b),(x,y) in combinations(points,2):
                if (a-b)*(x-y)<0:
                    t = (y-x)/(a-b+y-x)
                    best = max(best,t*a+(1-t)*x)
            result = u.crossing(cloud)
            self.assertEqual(result["margin"],best)
            self.assertEqual(u.feasible(cloud) is None,best>0)
