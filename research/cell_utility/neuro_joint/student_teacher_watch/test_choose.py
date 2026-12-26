from fractions import Fraction as Q
from unittest import TestCase

from . import choose as c


class Optimize(TestCase):
    def test_bounds(self):
        def oracle(k,n):
            return {name:(k*n,k*n+delta) for delta,name in enumerate(c.CONDITIONS)}
        for value in range(0,42):
            self.assertEqual(c.locate(oracle,4,Q(value),8),min(8,max(0,(value-1)//4)))

    def test_hard(self):
        proposed={}
        for name in c.s.a.KINDS:
            a=[0]*17
            b=[0]*17
            if name in c.CONDITIONS:
                b[1]=c.S
            else:
                a[2]=c.S
            proposed[name]=dict(trace=(a,b,0))
        out=c.fixed(proposed,32,7)
        self.assertLessEqual(out["resource"][0],12*c.t.GRID)
        self.assertGreaterEqual(out["resource"][1],12*c.t.GRID)
        self.assertGreater(out["resource"][0],11*c.t.GRID)
        self.assertTrue(out["risk"]<1000)

    def test_monotone(self):
        m=c.S
        row=[m//5]*5
        lengths=[c.l.total(c.l.survival(c.l.backward(row,k,15),c.EPS),15)[1] for k in range(1,16)]
        self.assertEqual(lengths,sorted(lengths))
