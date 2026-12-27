from functools import lru_cache
from itertools import product
from fractions import Fraction as F
import unittest
from ..direct_cancel_cells.model import LABELS,loss
from ..direct_cancel_tail.solve import optimize
from .guard import feasible,project,minimum,act


def grid(n):
    return (tuple(F(v,n) for v in (i,j,n-i-j)) for i in range(n+1) for j in range(n+1-i))


@lru_cache(None)
def best_leaf(prior,allowed):
    return max(min(loss(prior,LABELS[i])-loss(q,LABELS[i]) for i in allowed) for q in grid(12))


def truth(base,world):
    return 0 if 0 in world else 2 if base or 2 in world else 1


def exhaustive(prior,base,m,h,p):
    """All question choices, returned classes, and forecasts on the test grid."""
    worlds = tuple(product(range(3),repeat=m))
    @lru_cache(None)
    def game(known):
        candidates = [w for w in worlds if all(q==-1 or w[i]==q for i,q in enumerate(known))]
        reachable = tuple(sorted({truth(base,w) for w in candidates}))
        path = tuple((i,q) for i,q in enumerate(known) if q!=-1)
        if feasible(base,m,path)!=reachable:
            raise AssertionError("reachable support mismatch")
        best = best_leaf(prior,reachable)
        if len(path)<h:
            for i,s in enumerate(known):
                if s<0:
                    best = max(best,min(game(known[:i]+(v,)+known[i+1:]) for v in range(3))-p)
        return best
    return game((-1,)*m)


class Test(unittest.TestCase):
    def test_leaf(self):
        for prior in grid(6):
            for allowed in ((0,),(1,),(2,),(0,1),(1,2),(0,2),(0,1,2)):
                q,g = project(prior,allowed)
                self.assertEqual(g,best_leaf(prior,allowed))
                for i in allowed:
                    self.assertEqual(loss(prior,LABELS[i])-loss(q,LABELS[i]),g)

    def test_games(self):
        for base in (False,True):
            for prior in grid(3):
                if base and prior[1]:
                    continue
                for m in range(1,4):
                    for h in range(m+1):
                        for p in (F(0),F(1,20),F(1,2)):
                            self.assertEqual(minimum(prior,feasible(base,m,()),m,h,p),
                                             exhaustive(prior,base,m,h,p))

    def test_revelation(self):
        prior = (F(1,3),)*3
        self.assertEqual(feasible(False,3,((0,1),(1,1))),(0,1,2))
        self.assertEqual(feasible(False,3,((0,2),(1,1))),(0,2))
        self.assertEqual(feasible(False,3,((0,2),(1,0))),(0,))
        self.assertEqual(minimum(prior,(0,1,2),2,2,F(1,3)),0)
        self.assertEqual(minimum(prior,(0,1,2),2,1,0),0)

    def test_cost(self):
        legs = ((F(1,10),F(4,5),F(1,10)),)*2
        p = F(1,100)
        plans = optimize(False,legs,p)
        short = act(False,legs,[0,1],plans,"short",p,lambda k:2)
        full = act(False,legs,[0,1],plans,"safe",p,lambda k:2)
        self.assertEqual(len(short["path"]),1)
        self.assertEqual(short["support"],(0,2))
        self.assertEqual(len(full["path"]),2)
        self.assertGreaterEqual(short["actual_bound"],full["guarantee"])
        departed = act(False,legs,[0,1],plans,"safe",p,lambda k:0)
        self.assertEqual(departed["prepay"],2)
        self.assertEqual(len(departed["path"]),1)
        self.assertEqual(departed["actual_bound"],loss(departed["prior"],"refer")-p)
        # Buying just one status and projecting does not ensure nonnegative net after fees.
        bad = act(False,legs,[0,1],plans,"project",p,lambda k:1)
        self.assertEqual(bad["actual_bound"],-p)
