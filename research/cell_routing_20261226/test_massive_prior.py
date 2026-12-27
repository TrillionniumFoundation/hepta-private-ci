"""The two priors have different objectives; validate both and isolate development choice."""
import json
from pathlib import Path
import unittest

import numpy as np

from massive_cell import demonstrations
from massive_data import FRONT,N,dataset
from massive_prior import direct,evaluate,external,fitted,panels


class Priors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.task,bank = dataset()
        cls.data = external(cls.task)
        cls.demos = demonstrations(cls.task,bank)

    def test_coordinates(self):
        d = self.data
        self.assertEqual(d.examples.shape,(2200,64))
        self.assertLess(np.max(abs(np.linalg.norm(d.p,axis=0)-.25)),1e-14)
        self.assertTrue((d.p[-1]==0).all())
        self.assertFalse(np.any(d.exact&~d.earlier))
        self.assertEqual((d.exact.sum(),d.earlier.sum()),(3,18))
        buckets = panels(d,self.demos["center"])
        self.assertTrue(np.array_equal(buckets["known"]|buckets["missing"],buckets["new"]))
        self.assertFalse((buckets["known"]&buckets["missing"]).any())

    def test_objectives(self):
        rows,y = self.demos["center"].admit(15,7)
        x,p = self.data.x[rows],self.data.p
        labels = np.eye(60)[y]
        for lam in (4,16,64,256):
            zero = direct(x,y,p,"zero",lam,0)
            for beta in (.25,2):
                shift = direct(x,y,p,"shift",lam,beta)
                add = direct(x,y,p,"add",lam,beta)
                self.assertLess(np.max(abs(add-zero-beta*p)),1e-13)
                self.assertGreater(np.max(abs(shift-add)),1e-4)
                residual = x.T@(x@shift-labels)+lam*(shift-beta*p)
                self.assertLess(np.max(abs(residual)),1e-10)
                dual = beta*p+x.T@np.linalg.solve(x@x.T+lam*np.eye(len(x)),labels-x@(beta*p))
                self.assertLess(np.max(abs(dual-shift)),1e-11)

    def test_no_test_access(self):
        from dataclasses import replace
        task = self.task
        other = replace(self.data,y=None,examples=None,language=None,exact=None,earlier=None)
        stripped = replace(task,action=task.action[:FRONT].copy())
        f,b,g,_ = fitted(task,self.data,self.demos)
        u,v,h,_ = fitted(stripped,other,self.demos)
        self.assertEqual(g,h)
        self.assertTrue(all(np.array_equal(f[k],u[k]) for k in f))
        self.assertTrue(all(np.array_equal(a,c) for a,c in zip(b,v,strict=True)))
        for group in g.values():
            key = lambda r:(-r[2],-r[3],r[0],r[1])
            self.assertEqual(group["pick"],min(group["grid"],key=key)[:2])

    def test_report(self):
        doc,costs = evaluate()
        self.assertTrue(all(t>0 for t in costs.values()))
        self.assertEqual(json.loads(json.dumps(doc)),
                         json.loads(Path(__file__).with_name("massive_prior.json").read_bytes()))


if __name__=="__main__":
    unittest.main()
