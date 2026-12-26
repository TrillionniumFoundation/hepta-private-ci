from unittest import TestCase

from . import verify as v,dynamic as d


class Computation(TestCase):
    def test_direct(self):
        unit=v.TOTAL//16
        h=[unit*j for j in (2,1,1,3,9)]
        i=[unit*j for j in (1,5,2,7,1)]
        rows=(h,i,i,h)
        k,digits,pi,tail,measures,moves=v.build(rows,16)
        control=d.g.projection(rows,16)
        self.assertEqual(control["payload"],moves)
        actions,upper=v.backward(k,digits,pi,tail)
        self.assertEqual(d.optimize(control),(actions,upper))
        for law,mass in zip(measures,control["masses"],strict=True):
            direct,missing=v.forward(k,actions,law)
            trace=d.trace(actions,k,[d.rates(mass,v.TOTAL)]*16)
            self.assertEqual(direct,d.summary(trace,v.E))
            self.assertEqual(missing,trace[-1])
