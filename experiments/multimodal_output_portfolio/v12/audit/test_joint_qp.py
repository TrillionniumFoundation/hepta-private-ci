from itertools import product
from fractions import Fraction as Q
import unittest
from joint_qp import joint,example,dot


class ReferenceTest(unittest.TestCase):
    def test_two(self):
        self.assertEqual(example()["gap"],"9/128")
        self.assertEqual(joint([1,1],[[1,0],[0,1]],max_selected=1)[0],0)

    def test_degenerate_and_limits(self):
        self.assertEqual(joint([1,1],[[1,1],[1,1]])[0],Q(1,4))
        self.assertEqual(joint([2,3],[[0,0],[0,0]],limits=[([1,2],1)])[0],2)
        self.assertEqual(joint([2,3],[[0,0],[0,0]],fees=[3,4])[0],0)
        with self.assertRaises(ValueError):
            joint([1,2],[[0,0],[1,0]])

    def test_four_way_against_grid(self):
        h = [[int(i==j) for i in range(4)] for j in range(4)]
        def score(x):
            return sum(x)-dot(x,x)-sum(Q(1,32) for v in x if v)
        grid = [tuple(Q(i,8) for i in q) for q in product(range(9),repeat=4) if sum(q)<=8]
        for k in (1,2,4):
            value,w = joint([1]*4,h,fees=[Q(1,32)]*4,max_selected=k)
            self.assertEqual(score(w[:-1]),value)
            self.assertGreaterEqual(value,max(score(x) for x in grid if
                                             sum(v>0 for v in x)+int(sum(x)<1)<=k))
        self.assertEqual(value,Q(5,8))
