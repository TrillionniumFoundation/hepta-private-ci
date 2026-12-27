from itertools import permutations,product
from fractions import Fraction as F
from unittest import TestCase
from .limit import (moments,increment,capacity,interval,recover,tests,prices,
                    classify,BYTE,READ,QUANT)
from .analysis import profile


class TestLimit(TestCase):
    def test_multisets(self):
        r = (4,4,0)
        for n in range(1,7):
            for h0 in range(n+1):
                h = (h0,n-h0,0)
                base,variance = moments(h,r)
                a = set(permutations((0,)*h0+(1,)*(n-h0)))
                for t in range(n):
                    gain = F()
                    for sample in a:
                        y = sample[-1]
                        visible = sample[:t]
                        p = F(h0-visible.count(0),n-t)
                        gain += F(1,2)-2*(int(y==0)-p)**2
                    self.assertEqual(gain/len(a),base+increment(h,t))
                    self.assertEqual(variance,2*F(h0,n)*F(n-h0,n))

    def test_selection(self):
        fixed = increment((2,2,0),2)
        paths = set(permutations((0,0,1,1)))
        gated = [a for a in paths if a[0]==a[1]]
        self.assertEqual(len(gated),2)
        self.assertTrue(all(a[2]==a[3] for a in gated))
        self.assertEqual(fixed,F(1,6))
        self.assertLess(fixed,F(1,2))

    def test_modulo(self):
        for n in range(1,14):
            for h0 in range(n+1):
                h1 = n-h0
                for L in range(n):
                    for M in range(n-L):
                        R = capacity(h0,h1,L,M)
                        worst = 0
                        for a in range(max(0,L-h1),min(L,h0)+1):
                            bounds = interval(h0,h1,L,M,a)
                            possible = [x for x in range(M+1) if x+a<=h0 and M-x+L-a<=h1]
                            self.assertEqual(bounds,(possible[0],possible[-1]))
                            worst = max(worst,len(possible))
                            for x in possible:
                                self.assertEqual(recover(h0,h1,L,M,a,x%R),x)
                        self.assertEqual(worst,R)
        with self.assertRaises(ValueError):
            recover(1,2,1,1,1,1)
        with self.assertRaises(ValueError):
            capacity(3,2,2,3)

    def test_rounding(self):
        for n in range(1,50):
            for a in range(n+1):
                pos = F(a,n)
                lattice = F(round(pos*QUANT),QUANT)
                self.assertLessEqual(2*(lattice-pos)**2,F(1,2*QUANT**2))

    def test_visibility(self):
        samples = [("1",0,(2,4,3)),("3",1,(4,5,6)),("1",0,(1,0,2))]
        bins = profile(samples,2)
        self.assertEqual(dict(bins),{("1",0,2,4,False):1,("3",1,0,0,False):1,("1",0,1,2,True):1})

    def test_tariff(self):
        v = dict(n=4,fixed=F(0),local=F(1,10),sync=F(11,100))
        result = tests(v,1,1000,1,4,False)
        self.assertEqual(result["extra"],"unresolved")
        self.assertEqual(result["sync"]["free"],"no")
        t = prices({k:[x.numerator,x.denominator] for k,x in v.items()},1,1000)
        self.assertEqual(t["read_sync"],READ)
        self.assertEqual(t["byte_increment"],BYTE)
        self.assertEqual(classify(F(1,100),F(1,100)),"unresolved")
        self.assertEqual(classify(F(1,99),F(1,100)),"yes")
        v["local"] = v["sync"]
        self.assertEqual(tests(v,1,1000,1,4,False)["extra"],"no")
