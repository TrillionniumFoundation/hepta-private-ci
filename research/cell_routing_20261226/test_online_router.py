"""Small causal and numerical checks independent of the public archive."""
from copy import deepcopy
from math import exp,fsum,log
from unittest import TestCase

from online_router import ALL,ROUTES,LABELS,Stream,Smooth,weights,bucket,choose


def grid():
    return {k:{(a,b):[float(y==(b+i)%28) for y in LABELS] for a in LABELS for b in LABELS}
            for i,k in enumerate(("split","joint"),1)}


class Routing(TestCase):
    def test_backoff(self):
        z=Smooth([])
        self.assertAlmostEqual(z.predict((1,2))[3],1/28)
        self.assertEqual([bucket(i) for i in [0,1,7,8,9]],[0,1,1,2,2])
        z.add((1,2),3)
        x=1/28
        for p in [(3,4),(7,2),(1,2)]:
            x=(1+8*x)/9
            self.assertAlmostEqual(z.predict(p)[3],x)
            self.assertAlmostEqual(fsum(z.predict(p)),1.)
        self.assertEqual(z.support((1,2)),1)
        self.assertEqual(z.support((3,4)),0)

    def test_read_before_learning(self):
        state=Stream([],grid())
        n,q=state.predict((0,0))
        self.assertEqual(n,0)
        self.assertEqual(choose(q["live"]),0)
        row=state.reveal((0,0),8)
        self.assertEqual(row[1][1],0)
        self.assertEqual(state.hits["live"],0)
        self.assertEqual(state.predict((0,0))[0],0)
        self.assertEqual(state.live.support((0,0)),1)
        self.assertEqual(state.fixed.support((0,0)),0)
        self.assertEqual(choose(state.predict((0,0))[1]["live"]),8)

    def test_causal_decode(self):
        a=Stream([],grid())
        before=deepcopy((a.totals,a.live.table,a.events,a.fixed.table))
        g=a.generate((1,2))
        self.assertEqual((a.totals,a.live.table,a.events,a.fixed.table),before)
        self.assertEqual(g["split"],(3,4,5,6,7))
        self.assertEqual(g["joint"],(4,6,8,10,12))
        self.assertEqual(a.generate((1,2)),g)

    def test_eligibility(self):
        a=Stream([],grid())
        self.assertFalse(a.score()["passed"])
        a.request("abcdef")
        self.assertEqual(a.events,7)
        self.assertEqual(a.starts,0)
        self.assertFalse(a.score()["passed"])
        a.request("abcdefg")
        self.assertEqual(a.starts,1)
        self.assertTrue(all(0<=a.symbols[k]<=5 for k in ALL))

    def test_translation_and_extreme_gap(self):
        keys=("a","b")
        p=weights({"a":10000.,"b":10001.},keys)
        self.assertAlmostEqual(p[0],1/(1+exp(-.5)))
        self.assertEqual(weights({"a":1.e7,"b":0.},keys),[0.,1.])
        self.assertEqual(choose([0.5,0.5]+[0.]*26),0)

    def test_bound(self):
        a=Stream([(0,0,1)]*9+[(2,3,4)],grid())
        for j in range(60):
            a.reveal([(0,0),(2,3),(1,2)][j%3],(j**2+2)%28)
        result=a.score()
        for k,arms in ROUTES.items():
            oracle=sum(min(row[t] for t in arms) for row in a.totals)
            self.assertLessEqual(result["result"][k]["loss"]-oracle,6*log(len(arms))+1.e-9)
