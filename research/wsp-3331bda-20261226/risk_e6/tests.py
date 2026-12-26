"""Finite exhaustive controls for the interval upper bound and legal policies."""
import sys
sys.dont_write_bytecode = True
import unittest
import itertools
from oracle import (F, S, COST, Graph, Envelope, bellman, verify, build, OWN, worlds, risk, np)


def tiny(feep, feeq, r):
    # WAIT is the only legal continuation; child states settle immediately.
    masks = [[True,True,False,False,True,True]]+[[True,False,False,False,True,True]]*2
    graph = dict(n=3,masks=masks,edges=[[None,[(r,1,feep),(1-r,2,feeq)],None,None,None,None],
                                       [None]*6,[None]*6])
    keys = [(0,F(0)),(1,feep),(2,feeq)]
    aug = dict(keys=keys,index={k:i for i,k in enumerate(keys)},edges=graph["edges"])
    return Graph([0,1,1], graph, [F(3,5),F(2,23),F(19,20)],aug,
                 b"\x01\x04\x05",b"\x04\x04\x05",b"",b"")


class Controls(unittest.TestCase):
    def test_exact_mixed_optimum_and_bounds(self):
        gs = [tiny(F(1,80),F(1,3),F(3,11)),tiny(F(1,4),F(17,100),F(2,3))]
        arms = [bytes(row) for row in itertools.product((0,1,4,5),(0,4,5),(0,4,5))]
        for fixed in (False,True):
            env = Envelope(gs,fixed)
            pmf = [[g.score(a) for a in arms if not fixed or all(
                x in (1,2,3) or x==t for x,t in zip(a,g.forced))] for g in gs]
            truth = max(worlds.pool(combo,F(1))["J"] for combo in itertools.product(*pmf))
            eta,upper,cells = env.search()
            achieved = worlds.pool([g.score(bellman(g,eta,"fixed_terminal" if fixed else "full")[0])
                                    for g in gs],eta)["J"]
            self.assertTrue(achieved<=truth<=upper)
            self.assertLess(upper-achieved,F(1,500000))
            self.assertEqual(cells[0][0],-S)
            for lower,higher in [(-S,0),(0,1),(0,S),(S//2,S+3),(S,3*S),(3*S,3*S)]:
                us = F(env.upper(lower,higher),env.denom)
                for t in (F(lower,S),F(higher,S),F(higher+lower,2*S)):
                    brute = sum(max(risk.support_value(row,t) for row in rows) for rows in pmf)/2-t/4
                    self.assertLessEqual(brute,us)

    def test_interval_arithmetic_across_signs(self):
        for r in (F(0),F(1),F(1,3),F(11011,29003)):
            g = tiny(F(1,3),F(2),r)
            for p in (F(0),F(1),F(1,2),F(19,20),F(9500000001,10**10)):
                g.p[0]=p
                env = Envelope([g])
                for q in (-S,0,S//2,S,2*S,3*S):
                    t = F(q,S)
                    a,v = bellman(g,t)
                    verify(g,t,a,v)
                    self.assertTrue(v<=F(env.upper(q,q),S)<=v+F(1,10**6))

    def test_mixture_is_not_a_mean_of_tail_risks(self):
        good = dict(payoff={F(1):F(1)},calls=F(1))
        bad = dict(payoff={F(-1):F(1)},calls=F(1))
        self.assertEqual(worlds.pool([good,bad],F(1))["pooled_CVaR95"],1)
        self.assertEqual(sum(worlds.pool([a],F(1))["pooled_CVaR95"] for a in (good,bad)),0)

    def test_pinned_teacher_and_mask(self):
        g = build(worlds.sample(7131,1,"fixture")[0],OWN)
        for eta in (F(0),F(1),F(3,2)):
            a,v = bellman(g,eta)
            verify(g,eta,a,v)
            self.assertLessEqual(bellman(g,eta,"fixed_terminal")[1],v)
        g.law["masks"][0][0] = False
        with self.assertRaises(AssertionError):
            Envelope([g])


if __name__=="__main__":
    unittest.main()
