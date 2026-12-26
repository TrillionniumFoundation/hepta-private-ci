from fractions import Fraction as F
from itertools import product
from math import prod
from unittest import TestCase

from . import power as p


class TestOrdering(TestCase):
    def test_sequences(self):
        for mode,radius,n in product(p.MODES,p.RADII,range(1,7)):
            a = p.probabilities(F(47,55)+radius,mode)
            b = p.probabilities(p.TARGET,mode)
            tiny = []
            for path in product(range(3),repeat=n):
                x,y = prod(a[j] for j in path),prod(b[j] for j in path)
                if x:
                    tiny.append((y/x,x,y))
            left = p.RISK
            total = F(0)
            for priority,x,y in sorted(tiny,reverse=True):
                use = min(left,x)
                total += use*priority
                left -= use
            computed = p.solve(n,mode,radius)
            self.assertEqual(left,0)
            self.assertEqual(computed.power,total)
            self.assertEqual(computed.apply(a)[1],p.RISK)
            self.assertEqual(computed.apply(b)[1],total)

    def test_sorted_sums(self):
        for mode,radius in product(p.MODES,p.RADII):
            menu = p.setup(mode,radius)
            for n in (7,19,32):
                data = list(p.sorted_cells(n,menu))
                self.assertEqual(sum(x for _,_,_,x,_ in data),menu[0][1]**n)
                self.assertEqual(sum(y for _,_,_,_,y in data),menu[1][1]**n)
                self.assertEqual([row[0] for row in data],sorted((r[0] for r in data),reverse=True))
                est = p.solve(n,mode,radius)
                self.assertEqual(est.apply(p.probabilities(p.TARGET,mode)),(est.strict_power,est.power))

    def test_format(self):
        self.assertEqual(p.decimal(-F(5,7)),"-0.714285714285")
        self.assertEqual(p.decimal(F(10**9000-1,10**9000)),"0.999999999999")
        self.assertRaises(ArithmeticError,p.solve,0,"intent",F(0))
