from fractions import Fraction as F
import json
import unittest
from .check import HERE,extreme,net,tally,verify
from .roof import R,envelope,service
from .support import counts,discrete,FULL,integrate,LEVELS,margin,plan,terms


class Service(unittest.TestCase):
    def test_menu(self):
        self.assertEqual(tally(),{(c,f):n for c,f,n in counts()})
        for p in LEVELS:
            self.assertLess(terms(p)["breakeven"],terms(p)["pointwise"])
            self.assertEqual(integrate(p,terms(p)["breakeven"])["gain"],0)
            self.assertLess(integrate(p,1-FULL)["gain"],0)

    def test_regions(self):
        for c,f,_ in counts():
            for r in R:
                p=extreme(c,f,r)
                self.assertEqual(margin(c,f,p),net(c,f,p,0))
                for u in (1,c,800+c):
                    def diff(x):
                        return max(0,net(c,f,x,u))-max(0,net(c,f,x,0))
                    v=diff(p)
                    self.assertGreaterEqual(v,max(diff(0),diff(p/2),diff((p+r)/2),diff(r)))

    def test_census(self):
        record=json.loads((HERE/"roof.json").read_bytes())
        self.assertEqual(record,json.loads(json.dumps(service(),default=str)))
        self.assertEqual(verify(),json.loads((HERE/"check.json").read_bytes()))
        self.assertLess(envelope()["ratio_upper"],F(182,1000))

    def test_rule(self):
        pub=dict(deadline=6,initial_budget=3,target_tick=6,duration=[.25]*6,
                 read_price=[.01]*6,read_delay=[1]*4+[2,1],reliability=[.9]*6,
                 failure_probability=0.,latency_price=.005)
        self.assertEqual(discrete(pub),(14,0,4))
        self.assertEqual(plan(pub,FULL),4)
        self.assertIsNone(plan(pub,None))
        self.assertIsNone(plan(dict(pub,reliability=[.75]*6),FULL))
        self.assertEqual(plan(dict(pub,read_price=[.12]*5+[.01]),FULL),5)
        self.assertIsNone(plan(dict(pub,read_delay=[1]*5+[2]),FULL))
        with self.assertRaises(ValueError):
            discrete(dict(pub,latency_price=.0051))
