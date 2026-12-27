from fractions import Fraction as F
from itertools import permutations
import unittest

from . import actions as a,score


class Attribution(unittest.TestCase):
    def test_exhaustive(self):
        # All binary set functions on three members with a zero empty set.
        for bits in range(128):
            alarms = [0]+[(bits>>i)&1 for i in range(7)]
            for label in range(4):
                records = [([alarms],label)]
                value,rows = score.one(records,0,width=1)
                expected = [[F(0)]*6 for _ in range(3)]
                for order in permutations(range(3)):
                    stage = 0
                    for actor in order:
                        new = stage|(1<<actor)
                        diff = alarms[new]-alarms[stage]
                        if diff:
                            ix = (label-2 if label>=2 else 5) if diff>0 else (
                                  label+1 if label>=2 else 2)
                            expected[actor][ix]+=F(1,6)
                        stage = new
                self.assertEqual([row[3][:6] for row in rows],list(map(tuple,expected)))
                self.assertEqual(value[-1],alarms[-1]*(4 if label>=2 else -1))

    def test_veto(self):
        x = tuple(range(6))
        y = (0,1,9,10,11,12)
        z = (0,1,2,3,4,7)
        table,_ = a.compile_tables([([(0,2,0),(7,1,1),(14,0,2)],
                                      [[(x,True)],[(y,False)],[(z,False)]])])
        self.assertEqual(a.predict(x,table),(0,1,0,1,0,1,0,1))
        self.assertEqual(a.predict(y,table),(0,1,0,0,0,0,0,0))

    def test_mix(self):
        rows = [([(0,7,1,1,0,1,1,3)],3),([(0,0,0,0,6,0,0,2)],0)]
        prices,cells = score.one(rows,0,width=3)
        self.assertEqual(prices[7],F(7,6))
        self.assertEqual(sum(c[3][6] for c in cells),F(7,6))
