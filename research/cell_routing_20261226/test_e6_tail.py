"""Check each proof component using another enumeration or a fixed exact identity."""
from fractions import Fraction as Q
from itertools import permutations,product
from math import comb
import os
from pathlib import Path
import unittest

from e6_tail import (ARMS,DEN,N,beta,calculate,canonical,fits,invert,layers,old,
                     quantized,wealth_polynomial)


def binomial(n,k,p):
    return sum(comb(n,x)*p**x*(1-p)**(n-x) for x in range(k,n+1))


class Tail(unittest.TestCase):
    def test_complement(self):
        for n in range(1,11):
            for k in range(n+1):
                for h in range(8):
                    v = binomial(n,k,Q(h,7))
                    for alpha in [Q(1,800),Q(3,7),Q(1,4)]:
                        self.assertEqual(v<=alpha,fits(n,k,h,7,alpha))

    def test_exact_small_coverage(self):
        for n in [3,6,10]:
            for j in [0,4]:
                lower = [invert(n,k,j)[0] for k in range(n+1)]
                self.assertEqual(lower,sorted(lower))
                self.assertTrue(all(v>=old(n,k,j) for k,v in enumerate(lower)))
                # Supremum is from below at one of these finitely many thresholds.
                for k,v in enumerate(lower[1:],1):
                    self.assertLessEqual(binomial(n,k,v),Q(1,800<<j))

    def test_original(self):
        for j in range(21):
            a = [old(N,k,j) for k in range(N+1)]
            self.assertEqual(sorted(a),a)
            self.assertEqual(a[0],0)
            for k,v in enumerate(a[1:],1):
                self.assertLessEqual(comb(N,k)*v**k,Q(1,800<<j))

    def test_layer_improvement(self):
        self.assertEqual(layers([Q(1,8),Q(1,16),Q(1,4)]+[Q(0)]*18),Q(5,8))
        with self.assertRaises(ValueError):
            quantized([2,1]+[2]*19)

    def test_wealth_under_null(self):
        # Independent fair observations {0,2}, mean 1. Mixture expectation is 1.
        n = 6
        self.assertEqual(sum(comb(n,j)*beta(n,j) for j in range(n+1)),1)
        self.assertEqual(sum(sum(wealth_polynomial(row)) for row in product([0,2],repeat=n)),2**n)

    def test_pair_envelope(self):
        a,b = [0,0,1,4,9],[0,1,2,2,4]
        options = []
        for group in sorted(set(permutations(b))):
            coeff = wealth_polynomial([u+v for u,v in zip(a,group,strict=True)])
            options.append([sum(x*scale**j for j,x in enumerate(coeff)) for scale in (Q(1,10),1,10)])
        for j in range(3):
            self.assertEqual(options[0][j],min(v[j] for v in options))

    @unittest.skipUnless(os.getenv("E6_ROOT"),"set E6_ROOT to the fixed checkout")
    def test_inputs(self):
        root = os.environ["E6_ROOT"]
        r = calculate(root)
        self.assertEqual(canonical(r)+"\n",Path(__file__).with_name("e6_tail.json").read_text())
        for k in ARMS:
            p = r["methods"][k]["pooled"]
            self.assertLess(p["original"],p["calls"])
            self.assertLessEqual(p["right"]-p["calls"],Q(4,DEN))


if __name__=="__main__":
    unittest.main()
