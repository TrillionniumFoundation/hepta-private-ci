from itertools import product
import unittest

from . import integral as m


class Cuts(unittest.TestCase):
    def test_three(self):
        q=4
        weights=[0,1,3,4,6,1,8,4,1,4,1,3,9,1,2,3,7]
        binom=[1,4,6,4,1]
        for rate in (0,1,5):
            u=(8,-rate,2,-7)
            v=(10,-10,-4,-2)
            want=0
            for row in product(range(q+1),repeat=4):
                net=max(0,*(sum(x*y for x,y in zip(vv,row)) for vv in (u,v)))
                for t in row:
                    net*=binom[t]
                want+=net*weights[sum(row)]
            self.assertEqual(want,m.gain_three(q,weights,binom,u,v))

    def test_two(self):
        row=(-3,0,5,0)
        for rate in (0,-2):
            row=(-3,rate,5,rate)
            weights=list(range(9))
            want=0
            for vals in product(range(3),repeat=4):
                net=max(0,sum(x*y for x,y in zip(vals,row)))
                want+=net*weights[sum(vals)]*(2**vals.count(1))
            self.assertEqual(want,m.gain_two(2,weights,[1,2,1],row))
