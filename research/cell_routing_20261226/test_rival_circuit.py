from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import unittest
import numpy as np

from rival_circuit import build,cg
from rival_circuit_trial import verify_clock
from rival_peers import partition,run
from rival_place import place
from rival_edit import fit

ROOT=Path(__file__).resolve().parent


class Exact(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(8124)
        x=np.column_stack((rng.normal(size=(12,63)),np.ones(12)))
        self.y=np.arange(12)%3
        self.p=np.zeros((64,4))
        self.p[-1,0]=1
        self.g=build(x,self.y,self.p,1<<(np.arange(12)%4))
        self.params=(.5,1.,0.,0.)
        self.x=x

    def test_opposite_and_parallel(self):
        g=self.g
        d=(g.u@g.u.T)*(g.v@g.v.T)+np.eye(len(g.u))
        for j,row in enumerate(np.eye(len(d))):
            np.testing.assert_allclose(g.multiply(row,1.),d[j],atol=1e-14)
        self.assertEqual(len(g.first),len(g.u)*(len(g.u)-1)//2)
        w,_,res=g.fit(self.p,self.params)
        self.assertLess(res,1.e-11)
        np.testing.assert_allclose(w.w,fit(self.x,self.y,self.p,self.params).w,atol=1.e-10)
        with self.assertRaises(ValueError):
            g.fit(self.p,(.5,1.,1.,0.))
        with self.assertRaises(ValueError):
            cg(lambda x:-x,np.ones(4))

    def test_subset_and_empty(self):
        for keep in (np.arange(12)%2==0,np.zeros(12,bool)):
            g=self.g.take(keep)
            w,n,res=g.fit(self.p,self.params)
            np.testing.assert_allclose(w.w,fit(self.x[keep],self.y[keep],self.p,self.params).w,
                                       atol=1.e-10)
        with self.assertRaises(ValueError):
            partition(replace(self.g,peers=np.ones(12,int)),self.params)

    def test_exchange(self):
        g,report=place(self.g)
        self.assertEqual(report["balanced"]["rows"],[3,3,3,3])
        data=run(g,self.params,2)
        self.assertLess(data["residual"],2.e-11)
        self.assertGreater(data["steps"],0)

    def test_receipt(self):
        data=json.loads((ROOT/"rival_circuit.json").read_bytes())
        reports=[json.loads(line) for line in (ROOT/"rival_peer_runs.jsonl").read_bytes().splitlines()]
        verify_clock(reports,data)
        for k,graph in data.items():
            self.assertEqual(graph["withdrawal"]["requests"],graph["withdrawal"]["safe"])
            self.assertEqual(graph["withdrawal"]["states"],128)
            self.assertLessEqual(max(graph["balanced"]["units"]),graph["cap"])
            self.assertLess(graph["balanced"]["traffic"]["scalars"],graph["source"]["traffic"]["scalars"])
        bad=deepcopy(reports)
        bad[1]["result"]["payloads"]["scalars"]["reduction_bytes"]-=8
        with self.assertRaises(ValueError):
            verify_clock(bad,data)


if __name__=="__main__":
    unittest.main()
