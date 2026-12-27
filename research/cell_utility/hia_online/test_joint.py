import hashlib
import json
import unittest
from fractions import Fraction

import numpy as np

from .study_joint import HERE,Q,bound,guaranteed,moments,reference
from .joint import div,mirror,pack


class Joint(unittest.TestCase):
    def test_ties(self):
        for a in range(-100,101):
            for d in range(1,15):
                self.assertEqual(div(a,d),round(Fraction(a,d)))

    def test_reject(self):
        t = np.zeros((65,67),dtype=np.int64)
        self.assertEqual(len(pack(t,0)),17436)
        for i in (0,64,65):
            v = t.copy()
            v[64,64:66] = 1
            v[0,i] = 1
            with self.assertRaises(ValueError):
                pack(v,1)
        with self.assertRaises(ValueError):
            pack(t,8001)

    def test_evidence(self):
        rng = np.random.default_rng(2412261)
        for n in (3,45,512):
            x = rng.integers(0,2,size=(n,65))
            x[:,64] = 1
            y = np.eye(2,dtype=int)[rng.integers(0,2,n)]
            t = moments(x,y)
            w = mirror(t)
            b = reference(t)
            dir_ref = np.sign(x@(b[:,1]-b[:,0]))
            for v in (w,-w,np.zeros_like(w)):
                for use in (False,True):
                    ok = guaranteed(x,t,v,use)
                    self.assertTrue((dir_ref[ok]==np.sign(x@(v[:,1]-v[:,0]))[ok]).all())
            self.assertGreaterEqual(bound(t,w,b.T)['objective_gap_upper'],0.)

    def test_bound_panel(self):
        data = json.loads((HERE/"joint_results.json").read_bytes())
        self.assertEqual(hashlib.sha256((HERE/"joint.hepta").read_bytes()).hexdigest(),data["source"])
        self.assertEqual((data["cases"],data["rejected"]),(27,12))
        self.assertLess(max(v["objective_gap_upper"] for v in data["fits"].values()),9e-8)
        rows = [v for p in data["panels"].values() for v in p.values()]
        self.assertEqual([sum(v[k] for v in rows) for k in ("n","direct","tight","flips")],
                         [110985,110903,110985,0])
        self.assertTrue(all(v["hit"]==v["prior_hit"] for v in rows))
