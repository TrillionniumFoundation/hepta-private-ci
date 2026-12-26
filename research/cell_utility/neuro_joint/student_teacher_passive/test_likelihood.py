from fractions import Fraction as F
from itertools import product
from math import prod
from unittest import TestCase

from . import likelihood as l


class Likelihood(TestCase):
    def test_short_sequences(self):
        for n,radius,mode in product(range(1,7),l.p.RADII,l.obs.MODES):
            a = l.probabilities(F(47,55)+radius,mode)
            b = l.probabilities(l.p.TARGET,mode)
            cells = []
            for seq in product(range(3),repeat=n):
                x,y = prod(a[i] for i in seq),prod(b[i] for i in seq)
                cells.append((y/x,x))
            budget = l.p.RISK
            power = F(0)
            for key,value in sorted(cells,reverse=True):
                volume = min(value,budget)
                power += key*volume
                budget -= volume
            table = l.solve(n,mode,radius)
            self.assertEqual(table.power,power)
            self.assertEqual(table.apply(a)[1],l.p.RISK)
            self.assertEqual(table.apply(b)[1],power)

    def test_local_stop(self):
        o = l.obs
        for token,decision in ((o.HIT,0),(o.BLIND,28)):
            collect = o.Collector(o.TRAJECTORY,True,False)
            for event in range(o.COUNT):
                self.assertRaises(ArithmeticError,l.decide,collect,F(0))
                collect.start()
                collect.receive(o.MISS)
                collect.receive(token)
                collect.receive(o.READY)
            self.assertEqual(l.decide(collect,F(0)),(decision,False))

    def test_residual(self):
        for mode in l.obs.MODES:
            laws = [l.probabilities(F(1,4),mode,F(1,h)) for h in (96,150,250)]
            self.assertEqual(laws[0][0],laws[-1][0])
            self.assertGreater(laws[-1][2],laws[0][2])
