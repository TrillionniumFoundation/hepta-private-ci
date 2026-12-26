from fractions import Fraction as F
from itertools import product
import unittest

from integer_verify import Block,HALF,inverse,rounded


class Grid(unittest.TestCase):
    def test_signed(self):
        for n,d in product(range(-85,86),range(1,16)):
            self.assertEqual(rounded(n,d),round(F(n,d)))

    def test_parity(self):
        errors = 0
        for d,q in product(range(1,13),range(-5,6)):
            for num in range(-11*d,11*d+1):
                h = q-rounded(q*d-num,d)
                if d%2==0 and num%d==d//2:
                    self.assertEqual(h%2,q%2)
                    errors += h!=rounded(num,d)
                else:
                    self.assertEqual(h,rounded(num,d))
        self.assertGreater(errors,0)
        self.assertEqual(1-rounded(1,2),1)
        self.assertEqual(rounded(1,2),0)

    def test_integer_example(self):
        b = Block([[1,1],[0,1]],[1,0])
        q = [0,0]
        b.apply(q)
        self.assertEqual(q,[2*HALF,-HALF])
        self.assertEqual(inverse([[2,1],[1,1]]),(1,[[1,-1],[-1,2]]))

    def test_two_branch_rounding(self):
        for label in (0,1):
            b = Block([[1,1,1,1]],[label])
            for q0 in product(range(-2,3),repeat=4):
                q = list(q0)
                before = b.numerator(q)
                b.apply(q)
                err = [b.det*v-x for x,v in zip(before,q,strict=True)]
                for h in ([1,0,-1,1],[1,-1,0,2],[-2,-1,1,0]):
                    alt = [t-z for t,z in zip(q0,h,strict=True)]
                    b.apply(alt)
                    for j in range(4):
                        delta = b.det*h[j]-sum(h)+err[j]
                        self.assertEqual(alt[j],rounded(b.det*q[j]-delta,b.det))

    def test_rank(self):
        with self.assertRaises(ValueError):
            Block([[1,0],[1,0]],[1,1])
