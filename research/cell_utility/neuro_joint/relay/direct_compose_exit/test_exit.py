import unittest
from itertools import product,combinations,permutations
from fractions import Fraction as F
from collections import Counter
from .force import Controller,RULES,PARTITIONS,PAIRS,STATE,raw,abstract,partitions
from .schedule import dispatch,replay,fit,apply,signature
from ..direct_compose_rank.candidate import Candidate
from ..direct_compose_rank.rank import predict


def mock():
    old = dict(order=(1,2,0),models={})
    for mode,d in (("local",13),("parity",21),("state",21)):
        w = [F((j*j+6*j+7)%13,11) for j in range(d)]
        old["models"][mode] = dict(normal=w,gradient=list(map(float,w)))
    return old


def observations(rows=(0,1),writes=(1,2)):
    yield Candidate(0,0,False,False,b"")
    for n,r,e in product(writes,rows,(False,True)):
        for value in ((b"x",b"y",b"z") if r else (b"",)):
            yield Candidate(n,r,e,False,value)


class Test(unittest.TestCase):
    def test_abstraction(self):
        for n in range(1,256):
            for r in (0,2,4,8):
                for f in range(4):
                    a,b,c = abstract((n,r,f))
                    self.assertEqual((min(a,3),a%2,b,c),(min(n,3),n%2,min(r,3),f))
        self.assertEqual(partitions((0,0,0),(-1,-1,-1)),((2,2,2),))
        self.assertEqual(len(partitions((3,3,3),(-1,-1,-1))),5)

    def test_abstract_enumeration(self):
        old = mock()
        ctrl = Controller(old)
        universe = tuple(observations(writes=(1,)))
        alphabet = tuple({raw(c) for c in universe})
        for n in (1,2):
            for prefix in product(universe,repeat=n):
                metadata = {i:raw(c) for i,c in enumerate(prefix)}
                known = tuple(int(prefix[i].delta==prefix[j].delta) if j<n else -1 for i,j in PAIRS)
                outcomes = [predict(prefix+rest,old["order"],old["models"])[0]
                            for rest in product(universe,repeat=3-n)]
                for rule in RULES:
                    winners = {v[rule] for v in outcomes}
                    truth = next(iter(winners)) if len(winners)==1 and max(winners)<n else None
                    self.assertEqual(ctrl.forced(rule,metadata,known,alphabet),truth)

    def test_must_not_stop(self):
        ctrl = Controller(mock())
        self.assertIsNone(ctrl.forced("majority",{0:(2,1,0),1:(1,1,0)},(0,-1,-1)))
        self.assertEqual(ctrl.forced("majority",{0:(2,1,0),1:(1,1,0)},(1,-1,-1)),1)
        self.assertIsNone(ctrl.forced("majority",{0:(2,1,0),2:(1,1,0)},(-1,1,-1)))
        group = tuple(observations())[:3]
        a,b = replay(group,"errors",ctrl,(1,2,0))
        self.assertEqual((a,b["calls"]),(1,1))

    def test_matching(self):
        old = mock()
        ctrl = Controller(old)
        group = (Candidate(5,4,True,False,b"a"),Candidate(4,4,False,False,b"a"),
                 Candidate(6,5,False,True,b"z"))
        decisions = predict(group,old["order"],old["models"])[0]
        for rule,order in product(RULES,permutations(range(3))):
            winner,usage = replay(group,rule,ctrl,order)
            self.assertEqual(decisions[rule],winner)
            self.assertEqual(usage["dispatch"],usage["replies"])
            self.assertLessEqual(usage["query"],usage["calls"])
            if rule not in STATE:
                self.assertEqual(usage["query"],0)

    def test_order(self):
        c = tuple(observations())[:4]
        groups = {j:c[j:j+3] for j in range(2)}
        opts = {o:{k:Counter(calls=2+(o[1]!=k+1)) for k in groups} for o in permutations(range(3))}
        result = fit(groups,opts)
        self.assertEqual(result["adapt"],4)
        self.assertEqual(result["minimum"],5)
        self.assertEqual(apply(groups,opts,"errors",result)["adaptive"]["calls"],4)
