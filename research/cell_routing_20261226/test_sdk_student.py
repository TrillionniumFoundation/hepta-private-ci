"""Independent controls for student behavior, predictions, exact fitting and receipts."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import unittest

import numpy as np

from sdk_cost import edit,gradient_fit,summary
from sdk_dormant import estimate
from sdk_exact import exact
from sdk_identify import ambiguity,replay
from sdk_student import (Episode,HERE,SERVICES,association,body,demos,direct,forward,gradient,initialize,
                         iterative,main,models,observe,points,setup,tasks)


def load(name):
    return json.loads((HERE/("sdk_"+name+".json")).read_bytes())


class SDKStudent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.owner,cls.prefix = setup(os.environ["NEIGHBOR"])
        cls.report = main(cls.owner,cls.prefix)
        cls.rows = demos([0,1])
        cls.x,cls.y = points(cls.prefix,cls.rows)

    def test_received(self):
        observed = load("runner")
        self.assertEqual([observed["teachers"],observed["students"]],[80,720])
        for k,v in self.report["results"].items():
            self.assertEqual(v["tally"],load("student")["results"][k]["tally"])
            self.assertEqual(v["head"],load("student")["results"][k]["head"])
            self.assertEqual(observed["states"][k]["summary"],sha256(body(v["tally"])).hexdigest())
        self.assertEqual(self.report["results"]["both"]["tally"]["compose"]["unique"][0][8],5)

    def test_fit(self):
        w = direct(self.x,self.y)
        u,c,_ = gradient_fit(self.x,self.y)
        self.assertTrue(0<c<4096)
        self.assertLess(np.max(np.abs(w-iterative(self.x,self.y))),1e-10)
        self.assertLess(np.max(np.abs(w-u)),1e-9)
        self.assertEqual(len(set(association(self.x,self.y))),4)
        silent = (self.x==0).all(axis=0)
        self.assertFalse(w[silent].any())
        clone = self.x.copy()
        clone[:,0] = self.y[:,0]
        self.assertIsNone(association(clone,self.y)[0])

    def test_finite_difference(self):
        for hidden in (False,True):
            params = initialize(self.x.shape[1],4,hidden,623)
            gradients = gradient(params,self.x,self.y)
            def loss():
                logits = forward(params,self.x)[0]
                return (np.logaddexp(0.,logits)-self.y*logits).mean()
            for a,g in zip(params,gradients):
                for key in ((0,0),(-1,-1)) if a.ndim==2 else ((0,),(-1,)):
                    value = a[key]
                    a[key] = value+1e-6
                    upper = loss()
                    a[key] = value-1e-6
                    lower = loss()
                    a[key] = value
                    self.assertAlmostEqual(g[key],(upper-lower)/2e-6,places=7)

    def test_limits(self):
        for policy,end in ((lambda x,y:None,"abstain"),(lambda x,y:SERVICES[0],"limit"),
                           (lambda x,y:"other","invalid"),(lambda x,y:"reply","reply")):
            e = Episode(policy,())
            while e.choose()!="reply":
                pass
            self.assertEqual(e.end,end)
            self.assertLessEqual(len(e.done),4)
            self.assertEqual(e.result((),not e.done)[0],int(end=="reply"))
            with self.assertRaises(ValueError):
                e.choose()

    def test_permutation(self):
        self.assertEqual(ambiguity()["scores"],[3,7,7,15])
        self.assertEqual(ambiguity()["bound"],["5","3"])
        flipped = SERVICES[::-1]
        r = demos([1],flipped)
        models_,_ = models(self.owner,self.prefix,r,observe(self.owner,r),flipped,neural=False)
        for x,y in tasks("compose",flipped):
            session = Episode(models_["association"],x)
            while session.choose()!="reply":
                pass
            self.assertEqual(sorted(session.done),sorted(y))

    def test_exact(self):
        v = exact(self.prefix)
        for k in ("comparisons","digest","ties","margin","q24_errors"):
            self.assertEqual(v[k],load("exact")[k])
        self.assertEqual([v["comparisons"],v["q24_errors"]],[19200,0])
        with self.assertRaises(ValueError):
            edit(np.eye(2),np.zeros((2,1)),np.ones(2),np.zeros(1),-1)

    def test_times(self):
        for tag in ("cost_a","cost_b"):
            v = load(tag)
            self.assertEqual(summary(v["ns"]),v["range"])
            self.assertTrue(all(len(t)==15 and min(min(r) for r in t)>0 for t in v["ns"].values()))
            self.assertEqual(v["checks"]["digest"],load("exact")["digest"])

    @unittest.skipUnless(os.getenv("SDK_FULL"),"24 labelings, dormant controls")
    def test_full(self):
        self.assertEqual(replay(self.owner,self.prefix),load("identify"))
        self.assertEqual(estimate(self.prefix),load("dormant"))
