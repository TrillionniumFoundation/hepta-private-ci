import json
import os
from pathlib import Path
import unittest

import numpy as np
from scipy.sparse import csr_matrix

from talk_data import HERE
from talk_hub import Blocks,upload
from talk_hub_run import evaluate,inputs,gate
from talk_topology import decode,entries,layout,propose
from talk_words import joint,system


class Conditional(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(7401)
        x = rng.integers(-2,3,(100,24)).astype(float)
        x[:,-1] = 1
        self.x = csr_matrix(x)
        self.y = rng.integers(0,8,100)
        self.g,self.b,self.active = system(self.x,self.y)
        self.shards = [slice(0,60),slice(60,100)]

    def build(self,group):
        model = Blocks(group,len(self.active))
        for sl in self.shards:
            pair,_ = upload(self.x[sl],self.y[sl],self.active,group)
            model.receive(pair)
        model.check(self.g,self.b)
        return model

    def test_factor(self):
        for method in ("ordered","graph","shuffle"):
            group,_ = layout([self.x[sl,:16] for sl in self.shards],3,method=method,capacity=4)
            model = self.build(group)
            # Complete the uncentered Gram explicitly, including the constant.
            g = self.g.copy()
            g.flat[::len(g)+1] += 64
            g[-1,-1] -= 64
            h = np.r_[model.center,len(g)-1]
            for j,p in enumerate(model.index):
                for q in model.index[:j]:
                    v = g[np.ix_(p,h)]@np.linalg.solve(g[np.ix_(h,h)],g[np.ix_(h,q)])
                    g[np.ix_(p,q)] = v
                    g[np.ix_(q,p)] = v.T
            self.assertGreater(np.linalg.eigvalsh(g).min(),0)
            np.testing.assert_allclose(np.linalg.solve(g,self.b),model.solve(64),atol=1e-12)
            inv = np.linalg.inv(g)
            np.testing.assert_allclose(inv[np.ix_(model.index[0],model.index[1])],0,atol=1e-12)

    def test_complete(self):
        for group in (np.zeros(16,int),np.ones(16,int)):
            model = self.build(group)
            np.testing.assert_allclose(model.solve(64),joint(self.g,self.b,64),atol=1e-12)
            with self.assertRaises(ValueError):
                model.solve(0)

    def test_local(self):
        x = self.x[:,:16]
        u,v,s = decode(propose(x,np.ones(16,bool)),16,16)
        self.assertLessEqual(np.bincount(u).max(),4)
        self.assertTrue(np.all(u!=v))
        self.assertTrue(np.all((s>0)&(s<=1)))
        allow = np.zeros(16,bool)
        self.assertEqual(propose(x,allow),b"")
        m = self.build(np.arange(1,17))
        with self.assertRaises(ValueError):
            m.receive((entries(np.array([0]),np.array([1]),np.array([2.])),b""))
        with self.assertRaises(ValueError):
            decode(bytes(13),16,16)

    def test_record(self):
        d = json.loads((HERE/"talk_hub.json").read_bytes())
        old = json.loads((HERE/"talk_circuit.json").read_bytes())
        self.assertEqual(d["exact"],old["exact"])
        self.assertEqual(d["full"],old["cost"]["coo"]["full"])
        self.assertEqual(len(d["rows"]),41)
        for k,q in d["rows"].items():
            self.assertEqual(q["wire"],q["upload"]+sum(q["overhead"].values()))
            self.assertEqual(q["passes"],gate(q,d["exact"],d["full"]))
            self.assertEqual(sum(q["lengths"])+int(k.split("_")[0]),2048)
            self.assertLessEqual(max(q["lengths"]),128)
        self.assertFalse(any(q["passes"] for q in d["rows"].values()))

    @unittest.skipUnless(os.getenv("TALK_CACHE"),"TALK_CACHE")
    def test_replay(self):
        p = Path(os.environ["TALK_CACHE"])
        d,_ = evaluate(*inputs(p,p.parent/"words"))
        self.assertEqual(d,json.loads((HERE/"talk_hub.json").read_bytes()))
