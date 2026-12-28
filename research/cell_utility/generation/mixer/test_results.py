import json
import unittest
import numpy as np
from ..data import HERE
from .study import contrast


class MixtureReview(unittest.TestCase):
    def test_timing(self):
        a = json.loads((HERE/"mixer/results.json").read_bytes())
        costs = a["measurements"]
        self.assertEqual(len(costs),3)
        for c in costs:
            self.assertEqual(c["direct"],sum(c[k] for k in
                ("direct_input","direct_design","moments","solve")))
            self.assertEqual(c["hidden"],sum(c[k] for k in
                ("hidden_input","hidden_design","backprop")))
        for src,dst in (("direct","median_direct"),("hidden","median_bp")):
            self.assertEqual(a[dst],sorted(m[src] for m in costs)[1])
        self.assertEqual(a["faster"],a["median_direct"]<a["median_bp"])

    def test_bounds_and_controls(self):
        a = json.loads((HERE/"mixer/results.json").read_bytes())
        tr = a["training"]
        self.assertEqual(tr["symbols"],9885096)
        self.assertGreater(tr["clipped"],0)
        self.assertLess(tr["normal_residual"],1e-7)
        self.assertGreaterEqual(tr["gradient_gap"],0.)
        self.assertGreater(a["deletion"]["matrix_shift"],0)
        for name,p in a["panels"].items():
            v = p["metrics"]
            for k,t in p["tests"].items():
                self.assertAlmostEqual(t["gain"],v[k]["macro"]-v["primary"]["macro"])
                self.assertTrue(t["bounds"][0]>0 if k!="bp" else -.01<t["bounds"][0]<0)
                self.assertTrue(t["passed"])
            self.assertLess(v["bp"]["loss"],v["primary"]["loss"])
            self.assertLess(v["primary"]["squared"],v["bp"]["squared"])
            self.assertEqual(v["half"]["loss"]<v["primary"]["loss"],name=="test")
        self.assertTrue(a["passed"])

    def test_tolerance_is_directional(self):
        t = np.ones(40)
        s = contrast(dict(bp=.989*t,primary=t,consecutive=2*t,skip=t,scalar=1.001*t),3)
        self.assertFalse(s["bp"]["passed"])
        self.assertFalse(s["skip"]["passed"])
        self.assertTrue(s["scalar"]["passed"])
