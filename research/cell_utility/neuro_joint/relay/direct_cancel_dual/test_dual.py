import unittest
from fractions import Fraction as F
from itertools import product
from ..direct_cancel_cells.model import LABELS,loss
from .bound import UNIT,verify,extremes,upper,truth
from .solve import simplex,solve,GOAL


class Test(unittest.TestCase):
    def test_recovery(self):
        for row in ((0.1,0.3,0.6),(0.1,0.2,-0.01),(0,0,0),(1,2,3,4,5)):
            p = simplex(row)
            self.assertTrue(min(p)>=0 and sum(p)==1)
        with self.assertRaises(ValueError):
            simplex([1,float("nan")])

    def test_all_worlds(self):
        for base in (False,True):
            for m in range(1,5):
                for d in range(4):
                    for n in range(1 if base else 4-d):
                        prior = tuple(F(i,3) for i in (d,n,3-d-n))
                        record = solve(prior,base,m)
                        self.assertGreaterEqual(record["lower"],record["control"])
                        self.assertLessEqual(record["upper"]-record["lower"],GOAL)
                        values = []
                        for world in product(range(3),repeat=m):
                            y = LABELS[0 if 0 in world else 2 if base or 2 in world else 1]
                            values.append(loss(prior,y)-sum(loss(record["policy"][z],y) for z in world)/m)
                        self.assertEqual(record["lower"],min(values))

    def test_zero_mass(self):
        w = (F(1),)+(F(0),)*4
        prior = (F(1,3),)*3
        self.assertEqual(upper(prior,False,5,w),F(2,3))
        with self.assertRaises(ValueError):
            verify(prior,False,3,UNIT,w+w)

    def test_strict(self):
        prior = F(1,5),F(1,5),F(3,5)
        r = solve(prior,False,3)
        self.assertGreater(r["lower"],r["control"]+GOAL)
