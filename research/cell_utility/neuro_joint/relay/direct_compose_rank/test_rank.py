import unittest
from collections import Counter
import numpy as np
from .candidate import Candidate,census,frame,decode,visible
from .rank import exact,descent,policy,features,train
from .score import analyze


class Test(unittest.TestCase):
    def setUp(self):
        self.group = (Candidate(1,1,False,False,b"x"),Candidate(3,2,True,True,b"xy"),
                      Candidate(2,2,False,False,b"xy"))

    def test_frame(self):
        stats = Counter()
        census(self.group,stats)
        self.assertEqual(stats["exact/payload"],26)
        self.assertEqual(stats["digest/payload"],105)
        self.assertEqual(stats["reply"],3)
        self.assertEqual(stats["classes/2"],1)
        for kind in ("exact","digest","local"):
            raw = frame(self.group[0],kind)
            for bad in (raw[:-1],raw+b"x"):
                with self.assertRaises(ValueError):
                    decode(bad,kind)

    def test_visibility(self):
        self.assertEqual(visible([dict(role="assistant",text="hidden",reward=1)]),[dict(role="assistant")])
        rules = policy((1,0,2),self.group)
        self.assertEqual(rules,dict(prior=1,errors=0,majority=1,both=2))
        local = tuple(decode(frame(c,"local"),"local") for c in self.group)
        for i in range(3):
            for mode in ("local","parity"):
                self.assertEqual(features(mode,self.group,i),features(mode,local,i))
            self.assertEqual(len(features("state",self.group,i)),21)

    def test_numeric(self):
        rng = np.random.default_rng(117)
        for d in (1,3,13,21):
            x = rng.integers(0,2,(40,d))
            H = x.T@x+np.eye(d,dtype=np.int64)
            b = x.T@rng.integers(0,2,40)
            w,_ = exact(H,b)
            z,diagnostic = descent(H,b)
            self.assertTrue(diagnostic["converged"])
            self.assertLess(max(abs(a-b) for a,b in zip(map(float,w),z,strict=True)),1e-9)
            self.assertTrue(np.allclose(np.linalg.solve(H,b),z))

    def test_selection(self):
        groups = {("a",0):self.group,("b",0):self.group}
        labels = {("a",0):(1,0,0)}
        seal,held = train(groups,labels,{})
        self.assertEqual(set(held),{("b",0)})
        for y in ((1,0,0),(0,1,1)):
            audit = analyze(held,{("b",0):(y,dict(all=True,clean=True,opening=False,verified=False))})
            self.assertEqual(audit["all"]["success"]["prior"],y[0])
            self.assertEqual(audit["all"]["totals"]["oracle"],1)
            self.assertEqual(audit["opening"],{})
        self.assertEqual(seal["order"],(0,1,2))
