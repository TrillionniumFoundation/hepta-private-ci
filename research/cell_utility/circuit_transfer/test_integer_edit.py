from fractions import Fraction as Q
from itertools import combinations, product
from math import isqrt
import unittest

from hard_exact import dot,independent
from integer_edit import integer_minimum,span


class Integer(unittest.TestCase):
    def test_distance_range(self):
        for size in (1,2,5):
            for n in range(-11,12):
                for budget in (Q(),Q(1,7),Q(2),Q(5,2)):
                    c=Q(n,3)
                    self.assertEqual(list(span(c,size,budget)),
                                     [i for i in range(-12,13) if (i-c)**2<=size*budget])

    def test_signed_balance(self):
        for size in range(1,25):
            for r in range(-5,6):
                v,proof=integer_minimum([((1,)*size,r)],size)
                a,b=divmod(r,size)
                self.assertEqual(v,(a+1,)*b+(a,)*(size-b))
                self.assertEqual(proof["excess"],Q(b*(size-b),size))

    def test_independent_enumeration(self):
        # Any strictly better integer vector lies in this finite cube by its squared norm.
        atoms=[v for v in product((0,1),repeat=3) if any(v)]
        cube=list(product(range(-1,2),repeat=3))
        n=0
        for m in (1,2,3):
            for rows in combinations(atoms,m):
                for feasible in cube:
                    q=dot(feasible,feasible)
                    self.assertLessEqual(isqrt(q),1)
                    pairs=[(x,dot(x,feasible)) for x in rows]
                    b,_,_,bad=independent(pairs,0,3)
                    self.assertFalse(bad)
                    v,proof=integer_minimum(b,3)
                    best=min(dot(t,t) for t in cube if all(dot(x,t)==y for x,y in pairs))
                    self.assertTrue(proof["complete"])
                    self.assertTrue(all(dot(x,v)==y for x,y in pairs))
                    self.assertEqual(best,dot(v,v))
                    n+=1
        self.assertEqual(n,1701)

    def test_incomplete_search_is_explicit(self):
        v,p=integer_minimum([((1,0,1),1),((0,1,1),1)],3,cap=1)
        self.assertIsNone(v)
        self.assertFalse(p["complete"])
