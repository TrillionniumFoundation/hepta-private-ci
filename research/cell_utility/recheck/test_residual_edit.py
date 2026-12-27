import json
from pathlib import Path
import unittest
import numpy as np
from . import residual_edit as ed


class Edits(unittest.TestCase):
    def test_locked_summary(self):
        row = json.loads(Path(__file__).with_name("residual_edit.json").read_text())
        self.assertEqual(ed.summary(row["groups"]),row["summary"])
        self.assertEqual([row["summary"][k]["accepted"] for k in ("A","B","W","CGLS","GD")],
                         [0,0,48,48,0])
        self.assertEqual(len(row["groups"]),6)
        for g in row["groups"]:
            self.assertEqual([g["geometry"][k]["rank"] for k in ("x","t","z","wb")],[8,4,8,4])
            self.assertEqual([r["i"] for r in g["requests"]],list(range(8)))
            for r in g["requests"]:
                for name in ("W","CGLS"):
                    m = r["methods"][name]
                    self.assertTrue(m["solved"] and m["protected_scores"] and m["target_score"])
                    self.assertEqual(m["protected_values"],7)

    def test_duplicate(self):
        z = np.array([[1.,0.],[1.,0.]])
        p,info = ed.pin(z)
        self.assertEqual(info["rank"],1)
        d = np.array([1.,0.])
        for k in (True,False):
            v,_ = ed.descent(z,d,k,4)
            np.testing.assert_allclose(v,p@d)
            np.testing.assert_allclose(z@v,[.5,.5])
        p,info = ed.pin(z*0.)
        self.assertEqual(info["rank"],0)
        self.assertFalse(p.any())

    def test_project_two_sides(self):
        # Cross-check rank-one edit with a full flattened system.
        rng = np.random.default_rng(720)
        x,m = rng.normal(size=(5,3)),rng.normal(size=(7,2))
        d = np.zeros((5,7))
        d[-1,2] = 3.
        p,q = ed.pin(x)[0],ed.pin(m)[0]
        v = p@d@q.T
        mat = np.kron(x,m)
        full = np.linalg.lstsq(mat,d.ravel(),rcond=None)[0]
        np.testing.assert_allclose(v.ravel(),full,atol=1e-13,rtol=1e-12)
        np.testing.assert_allclose(mat.T@(mat@full-d.ravel()),0.,atol=1e-12)

    def test_target_indices(self):
        v = np.zeros((8,28))
        v[0,6] = 7
        t,j,d = ed.request(v,0,"skill")
        self.assertEqual((j,d,t[0,0]),(0,8.,8.))
        _,_,d = ed.request(v[:,:12],0,"semantic")
        self.assertEqual(d,-1.)
        self.assertEqual(v[0,0],0.)

    def test_typed_is_not_protected_score(self):
        v = np.ones((8,12),dtype=np.float32)
        p = v.copy()
        p[6,2] = 2.
        chk = ed.f32_checks(p,v,"semantic",0,0)
        self.assertEqual(chk["protected_values"],7)
        self.assertFalse(chk["accepted"] or chk["protected_scores"])
