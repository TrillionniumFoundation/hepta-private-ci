from fractions import Fraction as F
from itertools import product
from collections import defaultdict
from math import prod
import unittest
from .solve import optimize,run,Choice


def exhaustive(base,legs,p):
    """Enumerate worlds, policy paths and exact empirical conditional means."""
    best = {}
    m = len(legs)
    actions = [Choice()]
    for i in range(m):
        options = [None]+[j for j in range(m) if i!=j]
        actions.extend(Choice(i,n,c) for n,c in product(options,repeat=2))
    for a in actions:
        groups = defaultdict(lambda:[0,0,0])
        fees = F(0)
        for world in product(range(3),repeat=m):
            mass = prod(row[v] for row,v in zip(legs,world,strict=True))
            if not mass:
                continue
            seen = ()
            if a.first is not None:
                w = world[a.first]
                seen = (w,)
                j = a.normal if w==1 else a.cancel if w==2 else None
                if j is not None:
                    seen += (world[j],)
            y = 0 if 0 in world else 2 if base or 2 in world else 1
            groups[seen][y] += mass
            fees += len(seen)*p*mass
        risk = fees
        for row in groups.values():
            w = sum(row)
            risk += w-sum(x*x for x in row)/w
        if a.first is None:
            best["none"] = risk
        if a.normal is None and a.cancel is None:
            best["one"] = min(risk,best.get("one",risk))
        if a.normal==a.cancel:
            best["order"] = min(risk,best.get("order",risk))
        if len({a.normal,a.cancel}-{None})<=1:
            best["pair"] = min(risk,best.get("pair",risk))
        best["adaptive"] = min(risk,best.get("adaptive",risk))
    return best


def fixture():
    return tuple(tuple(F(x,8) for x in group) for group in ((1,2,5),(1,3,4),(2,5,1)))


class Test(unittest.TestCase):
    def test_worlds(self):
        values = ((F(0),F(1),F(0)),(F(1),F(0),F(0)),(F(0),F(0),F(1)),
                  (F(1,3),F(1,6),F(1,2)))
        for k in (1,2):
            for legs in product(values,repeat=k):
                for price in (F(0),F(1,12),F(1,2),F(1)):
                    for base in (False,True):
                        best = exhaustive(base,legs,price)
                        found = optimize(base,legs,price)
                        for name,r in best.items():
                            self.assertEqual(best["none"]-found[name].value,r)

    def test_gap(self):
        for price in (F(0),F(1,100),F(1,20),F(1,10),F(1)):
            for base in (False,True):
                best = exhaustive(base,fixture(),price)
                ans = optimize(base,fixture(),price)
                for name,r in best.items():
                    self.assertEqual(best["none"]-ans[name].value,r)
                if not price and not base:
                    self.assertEqual(best["adaptive"],F(204,1024))
                    self.assertEqual(best["pair"],F(207,1024))
                    self.assertEqual(best["none"]-ans["greedy"].value,F(207,1024))
                    self.assertEqual(ans["one"].first,2)
                    adaptive = ans["adaptive"]
                    self.assertEqual((adaptive.first,adaptive.normal,adaptive.cancel),(0,1,2))

    def test_observed(self):
        legs = fixture()
        a = optimize(False,legs,F(0))["adaptive"]
        for status,wanted in ((0,[0]),(1,[0,1]),(2,[0,2])):
            reads = []
            def query(i):
                reads.append(i)
                return status if i==0 else 1
            path,out = run(False,legs,a,query)
            self.assertEqual(reads,wanted)
            self.assertEqual([i for i,_ in path],wanted)
            self.assertEqual(sum(out),1)
