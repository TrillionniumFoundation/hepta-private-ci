from collections import Counter
from fractions import Fraction
from itertools import product
import random
import unittest

from .solve import prefix,interval,at_radius,radii,Q


class Tests(unittest.TestCase):
    def test_tail_signed(self):
        c=prefix([.5,.5+.25/Q,-.25/Q])
        self.assertIsNone(interval(c,Fraction(1,8)))
        self.assertEqual(interval(c,Fraction(1,4)),([Q//2,Q],[Q//2,Q]))

    def test_nonmonotone(self):
        c=[Fraction(99,10),Fraction(91,10),Fraction(Q)]
        self.assertIsNone(interval(c,Fraction(1,2)))
        self.assertEqual(interval(c,Fraction(9,10)),([9,9],[10,10]))

    def test_last(self):
        self.assertIsNone(interval([1,Fraction(Q)-1],Fraction(1,2)))

    def test_ties_and_zeros(self):
        c=[Fraction(1,2),Fraction(1,2),Fraction(Q)]
        s=10**10
        ans=at_radius(c,Fraction(1,2),(s,(-1,[1,0]),(0,[0,0])),0,Counter())
        self.assertEqual(ans,(0,(1,1)))
        ans=at_radius(c,Fraction(1,2),(s,(0,[0,0]),(0,[0,0])),0,Counter())
        self.assertEqual(ans,(0,(0,0)))

    def test_small_bruteforce(self):
        rnd=random.Random(2201)
        for _ in range(120):
            n=rnd.randrange(1,7)
            c=[Fraction(v+rnd.randint(-4,4),8) for v in sorted(rnd.choices(range(29),k=n))]
            c.append(Fraction(Q))
            g=[rnd.randrange(4) for i in range(n)]
            h=[rnd.randrange(4) for i in range(n)]
            a,b=(-rnd.randrange(19) for i in range(2))
            fixed=rnd.randrange(3)
            cap=rnd.randrange(6)
            spec=(cap*10**10,(a,g),(b,h))
            for r in radii(c):
                hits=[]
                choices=[[k for k in range(8) if abs(v-k)<=r] for v in c[:-1]]
                for seq in product(*choices):
                    if list(seq)!=sorted(seq):
                        continue
                    err=max(abs(a+sum(x*y for x,y in zip(seq,g))),
                            abs(b+sum(x*y for x,y in zip(seq,h))),fixed)
                    if err<=cap:
                        hits.append((err,seq))
                got=at_radius(c,r,spec,fixed,Counter())
                self.assertEqual(got,min(hits,default=None))


if __name__=="__main__":
    unittest.main()
