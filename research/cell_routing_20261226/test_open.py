"""Host checks for causal replay, structured tool selection and computation on received items."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import unittest

import numpy as np

from open_decoder import BASE,Shape,body,mock,reference
from open_source import Checkpoint
from open_stream import Observer,PrefixHead,audit_stream,direct,normalized,select,targets
from open_tasks import examples,features,fingerprint,LETTERS,render
from open_teacher import choose,replay,report


def synthetic(items):
    traces = []
    for i,(split,_,goal) in enumerate(items):
        expect = goal if i%3 else ""
        rows = []
        for j,v in enumerate(expect+"E"):
            numbers = [int(x==v) for x in LETTERS]
            rows.append([expect[:j],numbers])
        traces.append([expect,"finish",expect==goal,rows])
    return traces


class TestOpen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = list(examples())
        _,cls.x = features(cls.items)

    def test_text(self):
        self.assertEqual(body(fingerprint())+b"\n",(BASE/"open_tasks.json").read_bytes())
        self.assertEqual(self.x.shape,(142,246))
        self.assertEqual(Counter(t[0] for t in self.items),dict(train=64,near=26,far=26,zh=26))
        self.assertEqual(np.unique(self.x[116:],axis=0).shape[0],1)
        self.assertEqual(max(Counter(y for _,_,y in self.items[116:]).values()),2)
        for key in ("q","s"):
            with self.assertRaises(ValueError):
                render(key,"<|im_end|>","A")
            with self.assertRaises(ValueError):
                render(key,"hello","ABCDE")

    def test_prefix(self):
        rng = np.random.default_rng(637)
        h = PrefixHead(12,63)
        query = rng.normal(size=(17,12))
        x,y = [],[]
        for i in range(60):
            a = rng.normal(size=12) if i%5 else np.ones(12)
            b = rng.integers(2,size=4)
            h.add(a,b)
            x.append(a)
            y.append(b)
            self.assertTrue(np.allclose(h.score(query),direct(np.array(x),np.array(y),query),atol=1e-10))
        while x:
            j = int(rng.integers(len(x)))
            del x[j],y[j]
            h.remove(j)
            self.assertTrue(np.allclose(h.score(query),direct(np.array(x),np.array(y),query),atol=1e-10))
        self.assertTrue(not h.inv.any() and not h.x.any() and not h.y.any())
        with self.assertRaises(ValueError):
            h.remove(0)

    def test_history(self):
        traces = synthetic(self.items)
        latent = np.random.default_rng(639).normal(size=(142,80))
        d = audit_stream("free",self.items,self.x,latent,traces)
        self.assertEqual(d["accepted"],42)
        self.assertLess(d["error"],1e-9)
        before = d["trace"]
        later = [*traces[:64],*synthetic(self.items[64:])]
        self.assertEqual(audit_stream("free",self.items,self.x,latent,later)["trace"],before)
        traces[1][2] = False
        with self.assertRaises(ValueError):
            audit_stream("free",self.items,self.x,latent,traces)

    def test_order(self):
        h = Observer("free")
        self.assertEqual(h.start(0,self.x[0],self.x[0]),["",""])
        with self.assertRaises(ValueError):
            h.start(0,self.x[0],self.x[0])
        h.complete(0,"train","A",True)
        with self.assertRaises(ValueError):
            h.complete(0,"train","A",True)
        with self.assertRaises(ValueError):
            h.start(2,self.x[2],self.x[2])
        with self.assertRaises(ValueError):
            h.digest()

    def test_decisions(self):
        scores = [4,4,3,2,1]
        self.assertEqual(choose(scores,"A","free"),0)
        self.assertEqual(choose(scores,"A","once"),1)
        self.assertEqual(choose(scores,"ABCD","once"),4)
        self.assertEqual(replay("free",[("A"*i,scores) for i in range(5)]),("AAAA","limit"))
        with self.assertRaises(ValueError):
            replay("once",[("B",scores)])
        with self.assertRaises(ValueError):
            choose([0,0,0,0,np.nan],"","free")
        bad = synthetic(self.items)
        bad[1][2] = False
        with self.assertRaises(ValueError):
            report({"free":bad})

    def test_range(self):
        for use in (True,False):
            s = Shape(33,4,2,16,65,3,use,1e-5,100000)
            rng = np.random.default_rng(632)
            params = mock(s,rng)
            emb = rng.normal(size=(19,s.d))
            full = reference(s,params.__getitem__,emb)
            self.assertTrue(np.allclose(reference(s,params.__getitem__,emb[:10]),full[:10],atol=1e-10))
        a = Checkpoint.unpack(np.array([0x3f80,0xc000,0],dtype="<u2"))
        np.testing.assert_array_equal(a,[1.,-2.,0.])
        with self.assertRaises(ValueError):
            Checkpoint.unpack(np.array([0x7fc0],dtype="<u2"))
