from fractions import Fraction as F
from itertools import product,combinations
from unittest import TestCase
from .frames import encode,decode,calendar,bitmap
from .schedule import (A,SCALE,TOLL,MIX,PRIORS,VIEWS,slots,edges,evaluate,solve,
                       benefit,portfolio,value)
from .replay import support


def exact(a,t,m,h,shared):
    owners = [0]*t+[1]*m+[2]*h+[0]
    expected = F(0)
    mass = F(0)
    for values in product((0,1),repeat=len(owners)):
        urns = [[A-a,a] for _ in range(3)]
        fraction = F(1)
        for c,y in zip(owners,values,strict=True):
            urn = urns[0 if shared else c]
            fraction *= F(urn[y],sum(urn))
            urn[y] += 1
        local = F(a+sum(values[:t]),A+t)
        global_mean = F(a+sum(values[:-1]),A+t+m+h)
        expected += 2*fraction*((local-values[-1])**2-(global_mean-values[-1])**2)
        mass += fraction
    assert mass==1
    return expected


class TestClock(TestCase):
    def test_laws(self):
        for a in (4,6,7):
            for t,m,h in product(range(3),repeat=3):
                gain,harm = benefit(a,t,m+h,m*m+h*h)
                self.assertEqual(F(gain,SCALE),exact(a,t,m,h,True))
                self.assertEqual(F(-harm,SCALE),exact(a,t,m,h,False))
                if m+h:
                    self.assertGreater(min(gain,harm),0)

    def test_plans(self):
        for end in (0,8,15,32,53):
            rows = [[1+(c*i+i//7)%3 for i in range(max(0,end-c))] for c in range(8)]
            blocks,states = slots(rows)
            n = len(blocks)
            winners = portfolio(rows)
            for name,prior in PRIORS.items():
                costs = edges(blocks,states,prior)
                for t in MIX:
                    for v in VIEWS:
                        p = solve(costs,n,t,v)
                        full = range(1,n)
                        best = min((2*TOLL*r-value(evaluate(costs,n,s),t,v),r,s)
                                   for r in range(n) for s in combinations(full,r))
                        self.assertEqual(p,best[-1])
                        self.assertEqual(list(p),winners[f"{name}/{v}{t}"]["boundaries"])
                        if not t:
                            self.assertFalse(p)

    def test_ties(self):
        v = (TOLL,0,TOLL,0)
        entries = {(0,1):(0,)*4,(0,2):(0,)*4,(1,2):v}
        self.assertEqual(solve(entries,2,2,"all"),())
        entries = {(i,j):((2*TOLL,0)*2 if i and j==3 else (0,)*4)
                   for j in range(1,4) for i in range(j)}
        self.assertEqual(solve(entries,3,2,"paid"),(1,))

    def test_traffic(self):
        for n in range(18):
            for bits in (1,2):
                values = [i%(1<<bits) for i in range(n)]
                raw = encode(values,bits)
                self.assertEqual(decode(raw,n,bits),values)
                with self.assertRaises(ValueError):
                    decode(raw+b"X",n,bits)
                if n*bits%8:
                    with self.assertRaises(ValueError):
                        decode(raw[:-1]+bytes([raw[-1]|128]),n,bits)
            periods = [[1+i%3 for i in range(n)]]*8
            table,fee = calendar(periods)
            self.assertEqual(periods,table)
            self.assertEqual(fee,7*(14+(n+3)//4))
            self.assertEqual(bitmap(n,list(range(1,n+1,2))),7*(12+(n+7)//8))

    def test_stale(self):
        rows = [[1]*24 for _ in range(8)]
        programs = portfolio(rows)
        self.assertEqual(programs["primary/full"]["boundaries"],[1,2,3])
        self.assertEqual(programs["primary/changed"]["boundaries"],[1])
        self.assertEqual(programs["primary/paid2"]["boundaries"],[])
        self.assertEqual(programs["primary/all2"]["boundaries"],[1])
        with self.assertRaises(ValueError):
            support("1",1)
        with self.assertRaises(ValueError):
            support("3",0)
