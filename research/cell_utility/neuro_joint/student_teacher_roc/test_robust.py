from fractions import Fraction as Q
from unittest import TestCase

from . import robust as r


class Mixture(TestCase):
    def test_tiny(self):
        h=[45,45,10]
        i=[21,3,76]
        s=[3,21,76]
        weights,q,records=r.mix(h,i,s,[Q(0),Q(1)],5)
        grid=r.SCALE**3
        self.assertLessEqual(max(weights),q*r.SCALE**2)
        for cost in (i,s):
            self.assertLessEqual(sum(a*b for a,b in zip(weights,cost)),5*grid)
        profit=63*Q(sum(v*(a-b) for v,a,b in zip(weights,h,i)),grid*100)-Q(q,r.SCALE)
        target=63*Q(66*5,24*100)
        self.assertLess(abs(profit+Q(q,r.SCALE)-target),Q(1,10**20))
        top,price=r.dual(h,i,s,100,0,Q(1,2),Q(0))
        self.assertEqual(top,target)
        self.assertGreater(min(price),0)

    def test_unprofitable(self):
        row=[3,6,9]
        top,price=r.dual(row,row,row,18,0,Q(1),Q(0))
        self.assertEqual(top,0)
