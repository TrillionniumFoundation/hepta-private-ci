from fractions import Fraction as Q
from itertools import product
from unittest import TestCase

from . import tree as d


class Times(TestCase):
    def test_masses(self):
        policy=d.fixed(3,2)
        self.assertEqual(d.monotone(policy),dict(paths=8,pairs=12))
        summary=d.summary(policy,d.SCALE//2)
        self.assertEqual((summary["declare"],summary["pilot"],summary["active"],summary["sent"]),
                         (Q(1,2),3,Q(61,2),Q(67,2)))
        self.assertRaises(ArithmeticError,d.monotone,("T","AL"))
        self.assertRaises(ArithmeticError,d.fixed,17,1)

    def test_optimal(self):
        # Enumerate all depth-2 trees, including order-dependent terminal actions.
        pos,neg=4*d.SCALE//10,d.SCALE//20
        def decisions(depth):
            yield "A"
            yield "L"
            if depth:
                for left,right in product(decisions(depth-1),repeat=2):
                    yield (left,right)
        def score(node,q,t=0):
            if node=="L":
                return (0,0,t)
            if node=="A":
                return (1,64-t,64)
            left,right=(score(child,q,t+1) for child in node)
            return tuple((1-q)*a+q*b for a,b in zip(left,right))
        for penalty in (Q(0),Q(4,3),Q(175),Q(10**6)):
            best=Q(0)
            for node in decisions(2):
                real=score(node,Q(2,5))
                false=score(node,Q(1,20))
                best=max(best,real[1]-false[2]-penalty*false[0])
            found=d.evaluate(pos,neg,penalty,2)
            self.assertEqual(found["value"],best)
            d.monotone(found["policy"])

    def test_boundary(self):
        low,high,r=d.search(4*d.SCALE//10,d.SCALE//20,8)
        self.assertLessEqual(high["cost"],d.LEVEL)
        self.assertLessEqual(r*low["cost"]+(1-r)*high["cost"],d.LEVEL)
