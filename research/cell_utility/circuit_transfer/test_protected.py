from pathlib import Path
import json
import os
import tempfile
import unittest
import numpy as np
import protected as p


class Protected(unittest.TestCase):
    def test_gradient(self):
        rng = np.random.default_rng(801)
        f = rng.normal(size=(9,4))
        y = rng.normal(size=(9,3))
        z = rng.normal(size=(4,3))
        _,grad = p.objective(f,y,z)
        for i in np.ndindex(z.shape):
            e = np.zeros_like(z)
            e[i] = 1e-5
            diff = (p.objective(f,y,z+e)[0]-p.objective(f,y,z-e)[0])/2e-5
            self.assertAlmostEqual(diff,float(grad[i]),delta=1e-8)

    def test_projection(self):
        rng = np.random.default_rng(812)
        x = rng.normal(size=(8,6))
        old = rng.normal(size=(9,6))
        old[0] = old[1]
        x[4] = old[0]
        y = rng.normal(size=(8,3))
        pre = p.protect(x,old)
        # Independent primal solve restricted to the null space of flattened old features.
        g = p.outer(p.unit(old))
        h = p.outer(p.unit(x))
        rank = np.linalg.matrix_rank(g)
        _,_,v = np.linalg.svd(g,full_matrices=True)
        ker = v[rank:].T
        a = h@ker
        exact = ker@np.linalg.solve(np.eye(a.shape[1])+a.T@a,a.T@y)
        for method in ("solve","bp","adam"):
            w = p.compile_tensor(pre,p.fit(pre[3],y,method))
            np.testing.assert_allclose(g@w,0,atol=1e-10)
            if method!="adam":
                np.testing.assert_allclose(w,exact,atol=1e-10,rtol=1e-10)

    def test_full_anchor(self):
        x = np.eye(4)
        pre = p.protect(x,x)
        for method in ("solve","bp","adam"):
            weights = p.compile_tensor(pre,p.fit(pre[3],np.eye(4),method))
            np.testing.assert_allclose(weights,0,atol=1e-10)

    def test_saved(self):
        obj = json.loads((p.m.HOME/"protected.json").read_bytes())
        self.assertEqual((obj["anchor_count"],obj["training"],obj["test"]),(472,114,6650))
        self.assertFalse(obj["settlement"] or obj["production"])
        for k,r in obj["times"].items():
            self.assertEqual(len(r),10)
            for times in r:
                self.assertEqual(sum(times[:3]),times[3])
            np.testing.assert_array_equal(np.median(r,axis=0),obj["median_ns"][k])
        self.assertEqual(obj["scores"]["t"]["linear"]["fresh"],593)

    @unittest.skipUnless(os.getenv("TV199"),"external pinned inputs")
    def test_replay(self):
        with tempfile.TemporaryDirectory() as d:
            s = Path(d)/"actions"
            result = p.report(*(Path(os.environ[k]) for k in ("MENU183","MENU191","TV199")),s)
            stored = json.loads((p.m.HOME/"protected.json").read_bytes())
            self.assertEqual(p.m.digest(json.loads(s.read_bytes())),stored["sha256"])
            self.assertEqual(result["scores"],stored["scores"])
            self.assertTrue(result["passed"] and stored["passed"])
