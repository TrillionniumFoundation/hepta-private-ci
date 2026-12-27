from fractions import Fraction as F
from unittest import TestCase
from itertools import product
from ..direct_cancel_pair.outcomes import synthetic_value
from ..direct_cancel_pair.solve import solve as prev
from .optimize import solve,GOAL,repair
from .game import rows,scores,upper


def case(prior,b,m,p):
    a = prev(prior,b,m,p)
    return solve(prior,b,m,p,a["one"]["policy"],a["adaptive"]["upper"])


class Tests(TestCase):
    def test_counterexample(self):
        v = case((F(1,3),F(0),F(2,3)),True,4,F(1,20))
        self.assertGreater(v["lower"],v["nested"]+F(9,1000))
        self.assertLess(v["upper"]-v["lower"],GOAL)

    def test_every_world(self):
        for y in [(F(1,3),F(0),F(2,3)),(F(1,10),F(1,5),F(7,10))]:
            b = y[1]==0
            for m in (2,3,4):
                for p in (F(0),F(1,20)):
                    v = case(y,b,m,p)
                    outcomes = [synthetic_value(y,b,v,t,p) for t in product(range(3),repeat=m)]
                    self.assertEqual(min(outcomes),max(F(0),v["lower"]))
                    rates,post = v["policy"]
                    game,size = rows(y,b,m,p,post[:2],rates)
                    self.assertGreaterEqual(upper(game,size,v["weights"]),v["lower"])
                    self.assertTrue(all(x>0 for x in scores(game,post[2:])[size:]))
                    bad = tuple((F(1),F(0),F(0)) for _ in range(4))
                    fixed,e = repair(game,size,post[2:],bad)
                    self.assertTrue(0<=e<=1)
                    self.assertTrue(all(x>0 for x in scores(game,fixed)[size:]))

    def test_grid(self):
        for m in (2,3,4):
            for b in (False,True):
                for u in range(6):
                    for n in range(1 if b else 6-u):
                        prior = (F(u,5),F(n,5),F(5-u-n,5))
                        for p in map(F,("0","1/100","1/20","1/10")):
                            v = case(prior,b,m,p)
                            self.assertEqual(v["ambiguous"],0)
                            self.assertTrue(v["nested"]<=v["lower"]<=v["upper"]<=v["lower"]+GOAL)
