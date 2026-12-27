import unittest
from fractions import Fraction as F
from itertools import product
from types import SimpleNamespace as NS
from .value import gains,verify,other_terms,choose,posterior


class Test(unittest.TestCase):
    def test_marginals(self):
        choices = [tuple(F(v,3) for v in (d,n,3-d-n)) for d in range(4) for n in range(4-d)]
        for k in (1,2,3):
            for legs in product(choices,repeat=k):
                for base in (True,False):
                    g = gains(base,legs)
                    before = posterior(base,legs,1)
                    verify(base,legs,before,g)

    def test_zero(self):
        self.assertEqual(other_terms([F(1,2),F(0),F(1,2)]),(0,[0,F(1,4),0]))
        legs = [(F(1,2),F(0),F(1,2))]
        self.assertEqual(gains(False,legs),(F(1,2),))
        self.assertEqual(gains(False,[(1,0,0)]),(0,))
        self.assertEqual(gains(False,[(F(1,2),F(1,2),0)]*2),(F(1,8),)*2)

    def test_mixture(self):
        legs = [(F(1,4),F(3,4),F(0)),(F(3,4),F(1,4),F(0))]
        prior = posterior(False,legs,1)
        g = gains(False,legs)
        mixture = sum(g)/2
        hidden = F(0)
        for signal in range(2):
            weights = [x[signal]/2 for x in legs]
            mass = sum(weights)
            post = [posterior(False,[legs[1-i]],signal) for i in range(2)]
            combined = [sum(w*o[j] for w,o in zip(weights,post,strict=True))/mass for j in range(3)]
            hidden += mass*sum((p-q)**2 for p,q in zip(combined,prior,strict=True))
        self.assertTrue(0<hidden<mixture<max(g))

    def test_price_and_tie(self):
        live = [("date",{})]
        keys = (("x","2024-05-01"),)
        a = NS(keys=keys,base=False)
        self.assertEqual(choose(a,live,"value")[2],F(2,3))
        self.assertIsNone(choose(a,live,"value@2/3")[0])
        b = NS(keys=keys+(("z","2024-05-01"),),base=False)
        self.assertEqual(choose(b,live,"value")[0],0)
        self.assertEqual(choose(b,live,"late")[0],0)

    def test_cancellation_reversal(self):
        legs = [(F(1,10),F(9,10),0),(0,F(1,2),F(1,2))]
        a,b = gains(False,legs)
        self.assertLess(a,b)
        a,b = gains(True,legs)
        self.assertGreater(a,b)
