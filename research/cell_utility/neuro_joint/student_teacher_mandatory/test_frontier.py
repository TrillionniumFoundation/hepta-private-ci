from fractions import Fraction as F
from itertools import product
from math import prod
from unittest import TestCase

from . import frontier as f


class Frontier(TestCase):
    def test_sequences(self):
        for mode in f.x.MODES:
            u,v = (f.x.probabilities(q,mode) for q in (f.x.a.Q0,f.x.a.Q1))
            for n in range(1,6):
                outcomes = []
                for tape in product(range(len(u)),repeat=n):
                    a = prod(u[j] for j in tape)
                    b = prod(v[j] for j in tape)
                    outcomes.append((b/a,a))
                budget,power = f.p.RISK,F(0)
                for rank,mass in sorted(outcomes,reverse=True):
                    portion = min(mass,budget)
                    budget -= portion
                    power += rank*portion
                result = f.solve(n,mode)
                self.assertEqual(result.randomized,power)

    def test_wrong_guess(self):
        problem = f.Frontier(18,f.x.PRE)
        self.assertRaises(ArithmeticError,problem.verify,(0,0,0,18))
        correct = problem.verify(problem.suggest())
        self.assertLess(correct.risk,f.p.RISK)
        self.assertGreaterEqual(correct.risk+correct.tied_risk,f.p.RISK)

    def test_grid(self):
        for n in (1,10,24):
            result = [f.solve(n,mode) for mode in f.x.MODES]
            self.assertLessEqual(result[0].randomized,result[1].randomized)
            self.assertLessEqual(result[1].randomized,result[2].randomized)
