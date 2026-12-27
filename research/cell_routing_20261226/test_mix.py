"""Proof examples, exact thresholds and score equivalence on the fixed public panel."""
from fractions import Fraction as F
import json
from pathlib import Path
import unittest

import numpy as np

from mix_decision import Decoder,apply,invert,mask,multiply
from mix_panel import novel,overlap
from open_decoder import BASE


class Mix(unittest.TestCase):
    def test_inverse(self):
        self.assertIsNone(invert([[1,3],[2,6]]))
        a = [[3,2,1],[1,3,2],[2,2,6]]
        self.assertEqual(multiply(invert(a),a),np.eye(3,dtype=int).tolist())
        zero = [[0]*4 for _ in range(4)]
        d = Decoder(0,[0]*4,zero,zero)
        self.assertFalse(d.enabled)
        self.assertEqual(d.project([1,-1,0,1])["corrected"],9)
        with self.assertRaises(ValueError):
            Decoder(-1,[0]*4,zero,zero)

    def test_perfect_mixing(self):
        y = np.array([[(v>>k)&1 for k in range(4)] for v in range(16) if 1<=v.bit_count()<=2],
                     dtype=np.int64)
        n = len(y)
        rng = np.random.default_rng(693)
        for i in range(12):
            mat = np.vstack((np.eye(4,dtype=np.int64),rng.integers(-8,9,(5,4))))
            b = rng.integers(-5,6,9)
            x = b+y@mat.T
            d = n*y.T@y-np.outer(y.sum(axis=0),y.sum(axis=0))
            u = n*x.T@y-np.outer(x.sum(axis=0),y.sum(axis=0))
            self.assertTrue(np.array_equal(u,mat@d))
            dec = Decoder(n,y.sum(axis=0).tolist(),d.tolist(),(u.T@u).tolist(),q=64*(n+8)**2)
            self.assertTrue(dec.enabled)
            for subset in range(16):
                goal = [(subset>>k)&1 for k in range(4)]
                request = b+mat@goal
                z = (u.T@(n*request-x.sum(axis=0))).tolist()
                r = [F(c,n) for c in z]
                exact,known = dec.certify(r,z,0)
                self.assertTrue(all(known))
                self.assertEqual(exact["corrected"],subset)
                self.assertEqual(mask(apply(dec.integer(),r+[1])),subset)

    def test_scaled(self):
        rng = np.random.default_rng(691)
        for trial in range(100):
            a = rng.integers(-50,50,(24,4))
            m = rng.integers(-30,30,(16,4))
            dec = Decoder(43,[16,14,19,20],(m.T@m).tolist(),(a.T@a).tolist())
            x = rng.integers(-100000,100000,4).tolist()
            self.assertEqual(dec.project(x)["corrected"],mask(apply(dec.integer(),x+[1])))
        self.assertEqual(mask([F(0),F(1,10**40),-1,0]),2)

    def test_catalog(self):
        q = novel()
        self.assertEqual(overlap(q),[2048,2048,0])
        self.assertEqual(sum(len(y)==3 for k,t,y in q),1024)
        self.assertEqual(sum(y=="ABCD" for k,t,y in q),1024)

    def test_frozen(self):
        source = json.loads((BASE/"mix_score.json").read_bytes())
        sdk = json.loads((BASE/"mix_sdk.json").read_bytes())
        for k in ("catalog","actions"):
            self.assertEqual(source[k],sdk[k])
        for mode,v in source["runs"].items():
            self.assertFalse(v["clear"])
            f = v["fresh"]
            self.assertEqual(f["audit"]["flips"],0)
            self.assertTrue(v["training"]["active"])
            self.assertEqual(f["measures"]["corrected"],f["measures"]["exact"])
            self.assertLess(f["measures"]["corrected"]["good"],f["measures"]["ridge"]["good"])
            for key,a in f["measures"].items():
                self.assertEqual(a["good"],4*a["groups"]["3"][1]+a["groups"]["4"][1])
                self.assertEqual(a["raw"],[sum(z) for z in zip(*a["groups"].values(),strict=True)])
                if mode=="script" and key in ("corrected","direct"):
                    self.assertEqual(sdk["results"][key],a["raw"][:3])
