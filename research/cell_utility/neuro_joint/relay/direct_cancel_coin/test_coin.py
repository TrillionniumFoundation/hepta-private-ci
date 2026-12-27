from fractions import Fraction as F
from itertools import product
import unittest
from ..direct_cancel_guard.guard import feasible
from ..direct_cancel_cells.model import LABELS,loss
from .policy import best,offer,after,terms


def priors(base):
    for d in range(5):
        for n in range(5-d):
            if not base or n==0:
                yield F(d,4),F(n,4),F(4-d-n,4)


def payoff(prior,base,world,rule,delta):
    truth = LABELS[0 if 0 in world else 2 if base or 2 in world else 1]
    return [loss(prior,truth)-loss(after(prior,base,len(world),rule,delta,v),truth) for v in world]


class Test(unittest.TestCase):
    def test_grid(self):
        for base in (False,True):
            for m in (2,3,4):
                allowed = feasible(base,m,())
                for prior in priors(base):
                    out,delta = best(prior,allowed,m,37)
                    scores = [min(terms(prior,allowed,m,prior[0]*j/37)) for j in range(38)]
                    self.assertEqual((out,delta),(max(scores),prior[0]*scores.index(max(scores))/37))
                    self.assertGreaterEqual(out,0)
                    for rule in ("face","uniform"):
                        worst = min(sum(payoff(prior,base,world,rule,delta))/m
                                    for world in product(range(3),repeat=m))
                        self.assertEqual(out,worst)

    def test_private_draw(self):
        prior = F(1,2),F(0),F(1,2)
        price = F(1,50)
        buy,d,bound = offer(prior,True,2,price,"face")
        self.assertTrue(buy)
        self.assertGreater(bound,0)
        pay = payoff(prior,True,(1,0),"face",d)
        self.assertLess(pay[0]-price,0)
        other = payoff(prior,True,(1,1),"face",d)
        self.assertGreaterEqual(sum(pay)/2-price,bound)
        self.assertEqual(min(sum(pay),sum(other))/2-price,bound)
        self.assertFalse(offer(prior,True,2,price,"path")[0])
        self.assertFalse(offer(prior,True,2,price+bound,"uniform")[0])

    def test_shift(self):
        prior = (F(1,3),)*3
        for v in (0,1,2):
            self.assertEqual(after(prior,False,1,"face",F(0),v)[v],1)
        a = after(prior,False,2,"uniform",F(1,6),2)
        b = after(prior,False,2,"face",F(1,6),2)
        self.assertEqual(b[1],0)
        for label in ("refer","confirm"):
            self.assertLess(loss(b,label),loss(a,label))
