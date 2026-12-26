import json
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import unittest
import deadline as d

HERE = Path(__file__).resolve().parent


def brute(code,table):
    latency,a,h,r,f = code
    best = F()
    slot = None
    for k,fee in ((4,a),(5,h)):
        if not fee:
            continue
        c = F(latency+fee,800)+F(1,1<<36)
        prob = F(table[(r-60)//15],4096)
        error = F(f,20)
        # Independent terminal outcomes and actual utility, including STOP.
        pay = [(1-c,(1-error)*prob),(-1-c,(1-error)*(1-prob)),(-c,error)]
        net = sum(q*(v-5*max(-v,0)) for v,q in pay)-F(7,100)+F(1,100)
        if net>best:
            best = net
            slot = k
    return slot,best


class Deadline(unittest.TestCase):
    def setUp(self):
        self.r = json.loads((HERE/"deadline_replay.json").read_bytes())
        self.table = tuple(self.r["theory"]["table"])

    def test_domain(self):
        self.assertEqual(d.population(self.table),self.r["theory"])
        for code,w in d.domain():
            self.assertGreater(w,0)
            self.assertEqual(d.select(code,self.table)[:2],brute(code,self.table))
        self.assertEqual(d.population((0,0,0))["active"],0)

    def test_channel(self):
        q = [[.75,.25],[.125,.875]]
        self.assertEqual(d.calibrate(q),tuple((F(3,4)*r+F(1,8)*(100-r))*4096//100
                                             for r in d.RATE))
        with self.assertRaises(ValueError):
            d.calibrate([[.5,.8],[.1,.9]])
        with self.assertRaises(ValueError):
            d.select((6,4,8,90,0),self.table)
        self.assertEqual(d.select((6,8,8,90,0),self.table)[0],4)
        self.assertEqual(d.select((6,40,8,90,0),self.table)[0],5)
        self.assertIsNone(d.select((6,0,0,90,0),self.table)[0])

    def test_history(self):
        for k,v in product((4,5),(None,0,1)):
            for tick in range(7):
                due = None if tick<=k or tick==6 else dict(source_tick=k,due_tick=6)
                hist = [] if tick!=6 or v is None else [dict(observation_tick=6,source_tick=k,observation=v)]
                s = dict(terminal=False,broken=tick==6 and v is None,tick=tick,budget=3-int(tick>k),
                         history=hist,pending=due)
                self.assertEqual(d.action(k,s),(0 if v is None else v+4) if tick==6 else (2 if tick==k else 1))
                self.assertEqual(d.action(None,s),0)
                self.assertEqual(d.action(k,dict(s,budget=0)),0)
                self.assertEqual(d.action(k,dict(s,broken=True)),0)
                self.assertEqual(d.action(k,dict(s,pending=dict(source_tick=1,due_tick=2))),0)

    def test_private_replay_summary(self):
        group = self.r["prospective"]
        self.assertEqual(self.r["seeds"],list(range(20261226071,20261226079)))
        self.assertEqual(group["n"],1024)
        self.assertEqual(group["read"],sum(x["read"] for x in self.r["blocks"]))
        old = self.r["exposed"]
        self.assertEqual(old["counts"]["matches"],512)
        service = json.loads((HERE/"e6_service.json").read_bytes())
        for law,r in group["laws"].items():
            self.assertLessEqual(old["laws"][law]["support_gain"],
                                 service["laws"][law]["full0"]["fixed_support"]+.01+1e-15)
            for k in ("support_gain","coverage","calls"):
                self.assertAlmostEqual(r[k],sum(x["laws"][law][k] for x in self.r["blocks"])/8)
        for b in [old,group]+self.r["blocks"]:
            self.assertGreater(b["lower"],0)
            for y in b["laws"].values():
                self.assertGreater(y["min_slack"],0)
                self.assertGreater(y["support_gain"],b["lower"])
                self.assertGreaterEqual(y["j_gain"],y["support_gain"])
