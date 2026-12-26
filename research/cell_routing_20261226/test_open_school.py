"""Regression on synthetic controls, including withdrawal and finite differences for BP."""
from copy import deepcopy
import json
import unittest

import numpy as np

from open_admit import (FEATURES,LIMIT,SCHEMES,admitted,bp,data,decisions,direct,incremental,
                        init,objective,refit,withdrawn)
from open_decoder import BASE
from open_school import fit,summary
from open_tasks import examples,features
from test_open import synthetic


class School(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = list(examples())
        _,cls.x = features(cls.items)
        cls.train = cls.items[:LIMIT]
        rec = synthetic(cls.items)
        cls.all_rows = dict(s=rec,q=deepcopy(rec))
        cls.logs = {k:v[:LIMIT] for k,v in cls.all_rows.items()}

    def test_admission(self):
        sizes = dict(s=42,q=42,both=84,first=42,twice_s=84,twice_q=84,
                     all_s=64,all_q=64,all_both=128,gold=64,empty=0)
        for kind in SCHEMES:
            records = admitted(kind,self.train,self.logs)
            self.assertEqual(len(records),sizes[kind])
            z,y = data(records,self.x)
            a,b,gap,_ = incremental(z,y,self.x[64:],True)
            c,d = refit(z,y,self.x[64:])
            self.assertTrue(np.allclose(a,c,atol=1e-10,rtol=0))
            self.assertEqual(decisions(b),decisions(d))
            self.assertLess(gap,1e-10)
        with self.assertRaises(ValueError):
            admitted("both",self.items,self.all_rows)
        with self.assertRaises(ValueError):
            admitted("both",self.train,self.all_rows)
        with self.assertRaises(ValueError):
            data([(64,"s","A")],self.x)
        bad = deepcopy(self.logs)
        bad["q"][0][2] = True
        with self.assertRaises(ValueError):
            admitted("both",self.train,bad)

    def test_erase_one_source(self):
        for kind in SCHEMES:
            for key in ("s","q"):
                a = withdrawn(kind,self.train,self.logs,self.x,key)
                self.assertLess(a["error"],1e-10)
                self.assertEqual(a["restored"],42 if kind=="first" and key=="s" else 0)
        a = admitted("s",self.train,self.logs)
        b = admitted("twice_s",self.train,self.logs)
        x,y = data(a,self.x)
        xx,yy = data(b,self.x)
        # A duplicate of the entire dataset halves the effective ridge.
        half = (self.x@x.T)@np.linalg.solve(x@x.T+2*np.eye(len(y)),y)
        np.testing.assert_allclose(half,direct(xx,yy,self.x),atol=1e-10,rtol=0)

    def test_bp(self):
        rng = np.random.default_rng(243)
        x = rng.normal(size=(8,5))
        y = rng.integers(0,2,size=(8,4))
        p = init(5)
        _,g = objective(p,x,y)
        def loss(row):
            logits,_ = objective(row,x,y)
            return float((np.logaddexp(0.,logits)-y*logits).sum()/len(y))
        for j,w in enumerate(p):
            for i in np.ndindex(w.shape):
                old = w[i]
                w[i] = old+1e-5
                high = loss(p)
                w[i] = old-1e-5
                low = loss(p)
                w[i] = old
                self.assertLess(abs((high-low)/2e-5-g[j][i]),1e-8)
        self.assertTrue(np.array_equal(bp(x,y,x),bp(x,y,x)))

    def test_test_window_is_read_only(self):
        a,b = fit(self.items,self.x,self.all_rows,False)
        changed = deepcopy(self.all_rows)
        for k in ("q","s"):
            for v in changed[k][LIMIT:]:
                v[2] = not v[2]
        c,d = fit(self.items,self.x,changed,False)
        self.assertEqual(b,d)
        self.assertNotEqual(a["census"],c["census"])
        with self.assertRaises(ValueError):
            summary(self.items,["AA"]*78,self.all_rows)

    def test_sdk_control(self):
        a,_ = fit(self.items,self.x,self.all_rows,False)
        check = json.loads((BASE/"open_control.json").read_bytes())
        self.assertEqual(a["census"]["train"],check["train"])
        self.assertEqual(set(check["sdk"]),set(a["outputs"]))
        for k,v in a["outputs"].items():
            self.assertEqual(check["sdk"][k],v["coverage"]["test"][:3])
        self.assertEqual(sum(r[0] for r in check["sdk"].values()),1092)
