from fractions import Fraction
import json
import unittest

import numpy as np

from learned_local import NODES,COUNT,encode,observe,partner,probe,score,statistic,train,verify
from learned_fit import HERE,joined,SEEDS
from learned_score import apply,changes,edges,outcomes,uncertainty


class Learned(unittest.TestCase):
    def test_price_floor_and_ties(self):
        t = statistic()
        for j in (1,2):
            for i in range(96):
                observe(t,5,j,int(i==0))
        self.assertEqual(partner(0,5,t,[],True),0)
        for j in (2,1):
            observe(t,5,j,1)
        self.assertEqual(partner(0,5,t,[],True),1)
        self.assertEqual(partner(0,5,t,[]),1)

    def test_conservative_deletion(self):
        trial = [(4,1,2,1)]
        p,_,_ = train(0,trial)
        self.assertEqual((p["safe"][1],p["context"][1]),(0,2))
        observations = trial+[(8,1,2,1)]
        self.assertEqual(train(0,observations)[0]["safe"][1],2)
        self.assertEqual(train(0,observations,True),train(0,observations[::-1],True))

    def test_rationals(self):
        totals,omit = statistic(),statistic()
        rng = np.random.default_rng(31)
        for i in range(768):
            k,j,s = (int(rng.integers(n)) for n in (64,4,3))
            observe(totals,k,j,s-1)
            if i%3==1:
                observe(omit,k,j,s-1)
        for j in NODES:
            for k in range(COUNT):
                a,b = score(totals,omit,j,k)
                n,s = np.subtract(totals[j][COUNT],omit[j][COUNT]).tolist()
                m,u = np.subtract(totals[j][k],omit[j][k]).tolist()
                self.assertEqual(Fraction(a,b),(u+4*Fraction(s,n+4))/(m+4))

    def test_frame(self):
        b = encode(0,[(4,1,2,-1),(8,1,2,1)])
        self.assertEqual(verify(b)["totals"][2],[2,0])
        for bad in (b[:-1],b+b"0",b"A"+b[1:],encode(0,[(4,1,0,1)]),encode(0,[(1,0,1,1)]),
                    encode(2,[(2,64,1,-1)]),encode(0,[(4,2,3,2)])):
            with self.assertRaises(ValueError):
                verify(bad)

    def test_partners(self):
        for i in NODES:
            seen = {probe(s,"airline",i,0,i,1,6) for s in SEEDS}
            self.assertEqual(seen,set(NODES)-{i})
        t = bytes(np.repeat(np.arange(4,dtype=np.uint8),64)).hex()
        obs = dict(node=np.array([0,2,3]),keys=np.array([0,11,63]),
                   choices=np.arange(12).reshape(3,4))
        dest = apply(obs,t)
        y,req = outcomes(obs,dest)
        self.assertEqual(y.tolist(),[0,6,11])
        self.assertEqual(int(req.sum())+int(edges(obs["node"],dest).sum()),0)

    def test_weighting(self):
        x = uncertainty([dict(positions=10,local=0,safe=10,pooled=20)]*3)
        self.assertEqual(x["local"]["interval_micro_pp"],[1000000]*3)
        self.assertEqual(x["pooled"]["interval_micro_pp"],[-1000000]*3)

    def test_frozen(self):
        for d in ("airline","retail"):
            lock = json.loads((HERE/f"learned_dev_{d}.json").read_text())
            r = json.loads((HERE/f"learned_{d}.json").read_text())
            self.assertEqual(joined(lock["primary"],"safe"),lock["versions"][0])
            self.assertEqual(changes(lock["primary"]),r["changes"])
            self.assertEqual(r["draws"],uncertainty(r["tasks"]))
            self.assertEqual(len(r["seeds"]),32)
            for run in r["seeds"]:
                self.assertEqual(int(np.sum(run["edge_net100"])),
                                 run["net100"]-r["totals"]["local"]["all"]["net100"])
            self.assertEqual(sum(v["requests"] for v in r["links"]),
                             r["totals"]["safe"]["all"]["requests"])
            self.assertEqual(sum(v["gained"]-v["lost"] for v in r["links"]),
                             r["totals"]["safe"]["all"]["matches"]-r["totals"]["local"]["all"]["matches"])
            for k,v in r["totals"].items():
                self.assertEqual(sum(t[k] for t in r["tasks"]),v["all"]["net100"])


if __name__=="__main__":
    unittest.main()
