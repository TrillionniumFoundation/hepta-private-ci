from fractions import Fraction as Q
from unittest import TestCase

from . import curve as c


class ROC(TestCase):
    def test_dynamics(self):
        self.assertEqual(c.upper(c.P,0),62*c.UNIT)
        self.assertEqual(c.upper(c.P,c.P),0)
        for h,i in ((10,1),(94,38),(99,98),(52,3),(64,9)):
            a=h*c.P//100
            b=i*c.P//100
            score=c.b.optimize(a,b,Q(0))[1]
            self.assertEqual(Q(c.upper(a,b),c.UNIT),score)

    def test_fractional(self):
        first=[13,5,2]
        second=[3,5,12]
        indices=c.order(first,second)
        h,i=c.ranges([first,second],indices,20)
        cover=c.cover(h,i,20)
        top,splits,position=c.refine(h,i,20,cover,Q(0),Q(0),extra=10)
        self.assertEqual(len(splits),10)
        for k in range(20):
            num=k
            fill=0
            for a,b in zip(first,second):
                use=min(b,num)
                fill+=Q(use*a,b)
                num-=use
            pos=int(fill*c.P/20)
            neg=k*c.P//20
            self.assertGreaterEqual(top,Q(c.upper(pos,neg),c.UNIT))
