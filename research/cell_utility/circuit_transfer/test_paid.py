from hashlib import sha256
from itertools import product
import json
import unittest

from paid_policy import CUTS,Policy,address,fit
from paid_study import HERE,DAYS,PLAN,gate,run,score,requests,fingerprint

Q=("SFO","LAX",17,"economy",3)


class Simulator:
    def __init__(self,p,q):
        self.calls=[0,0]
        self.offers=[p,q]

    def connection(self,q):
        day=int(q[2][-2:])-17
        if self.calls[1]!=day:
            raise ValueError("order")
        self.calls[1]+=1
        return self.offers[day]

    def solve(self,q):
        return None,self.offers[int(q[2][-2:])-17]


class TestPaid(unittest.TestCase):
    def test_address(self):
        self.assertEqual((len(CUTS),CUTS[0],CUTS[-1]),(12,100,650))
        for i,c in enumerate(CUTS):
            self.assertEqual(address("economy",c),i+1)
            self.assertEqual(address("business",c-1),i+13)
        for v in (0,True,None,-1):
            with self.assertRaises(ValueError):
                address("economy",v)

    def test_states(self):
        p=Policy("cold",None,0)
        self.assertEqual(p.decide(Q,200),(False,False,False))
        with self.assertRaises(ValueError):
            p.settle(False)
        with self.assertRaises(ValueError):
            p.decide(Q,201)
        with self.assertRaises(ValueError):
            p.close()
        p.settle(None)
        self.assertFalse(any(p.n))
        p.close()
        with self.assertRaises(ValueError):
            p.decide(Q,100)
        p=Policy("audit",None,0)
        self.assertEqual(p.decide(Q,200),(False,True,False))
        with self.assertRaises(ValueError):
            p.settle(None)
        p.settle(True)
        for _ in range(4):
            self.assertEqual(p.decide(Q,201),(True,False,True))
            p.settle(False)
        self.assertEqual(p.decide(Q,245),(False,True,False))
        p.settle(False)
        p.close()
        self.assertFalse(any(p.n+p.h))

    def test_cheapest(self):
        for a,b,mode in product((None,100,120),(None,100,120),("always","stop","audit","cold")):
            env=Simulator(a,b)
            path=run(env,[Q],Policy(mode,None,0))
            r=score(Simulator(a,b),[Q],path,mode)
            self.assertEqual(r["calls"],1+int(a is None or mode in ("always","audit")))
            self.assertEqual(r["ok"],int(mode=="always" or a is None or b is None or b>=a))
            self.assertEqual(r["feedback"],int(mode in ("always","audit") and a is not None))
        rows,_=run(Simulator(100,90),[Q],Policy("stop",None,0))
        bad=tuple([rows[0][:-1]+(90,)])
        with self.assertRaises(ValueError):
            score(Simulator(100,90),[Q],(bad,fingerprint(bad)),"stop")
        with self.assertRaises(ValueError):
            score(Simulator(100,90),[Q],(rows,""),"stop")

    def test_cut(self):
        for labels in product((False,True),repeat=6):
            data=[("economy",p,b) for p,b in zip([2,2,5,6,7,7],labels,strict=True)]
            def value(t):
                r=[5*int(y)-1 for c,p,y in data if t is not None and p>=t]
                return sum(r),-len(r)
            expected=max([None,2,5,6,7],key=value)
            self.assertEqual(fit(data)["thresholds"]["economy"],expected)

    def test_design(self):
        a=requests([("SFO","LAX")])
        self.assertEqual(len(set(a)),60)
        self.assertEqual(set(t[2] for t in a),set(DAYS))
        self.assertEqual(set(t[4] for t in a),{2,3})
        self.assertEqual(sha256((HERE/"PAID_PLAN.md").read_bytes()).hexdigest(),PLAN)

    def test_gate(self):
        row=lambda l:dict(parts=[dict(fifths=x) for x in l],total=dict(fifths=sum(l)))
        base=row([1,1,1,1])
        m={n:base for n in ("stop","always","sample","bucket","cut")}
        m["serve"]=row([1,2,2,2])
        self.assertFalse(gate(m)["passed"])
        m["serve"]=row([2,2,2,2])
        self.assertTrue(gate(m)["passed"])
