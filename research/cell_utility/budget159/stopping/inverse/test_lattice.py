from fractions import Fraction
from math import ulp,nextafter,inf
from random import Random
import unittest

from ..events import first,scalar
from .lattice import inverse,word,floor_word,units,magnitude,LIMIT,SIGN


class IntegerChecks(unittest.TestCase):
    def test_round(self):
        for i in range(0,2070,7):
            for n in (1<<i,(1<<i)-1,(1<<i)+1):
                a,b = magnitude(n,False),magnitude(n,True)
                self.assertTrue(units(a)<=n<=units(b) and b-a<=1)
                self.assertEqual(units(floor_word(-n)),-units(b))
        for n in (LIMIT,SIGN+LIMIT,-1,1<<64):
            with self.assertRaises((ValueError,RuntimeError)):
                units(n)

    def test_inversion(self):
        def compare(u,b,t,strict):
            def stop(k):
                q = u+(b-scalar(k))
                return q<t if strict else q<=t
            ref = 0 if stop(0) else first(0,word(64.),stop)[0]
            self.assertEqual(inverse(word(u),word(b),word(t),strict),ref)
        edge = [0.,-0.,ulp(0.),-ulp(0.),1.,nextafter(1.,inf),-1.,nextafter(-1.,0.)]
        for u in edge:
            for b in edge:
                for t in edge:
                    for strict in (False,True):
                        compare(u,b,t,strict)
        rand = Random(76411)
        for i in range(4000):
            vals = [rand.uniform(-1,1)*2.**rand.randint(-1074,4) for _ in range(3)]
            compare(*vals,bool(i%2))

    def test_exact_scale(self):
        for x in (0.,1.,-4.,ulp(0.),nextafter(inf,0.)):
            self.assertEqual(Fraction(units(word(x)),1<<1074),Fraction(x))
