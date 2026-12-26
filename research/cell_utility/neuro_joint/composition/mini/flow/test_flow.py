import json
import os
from pathlib import Path
from unittest import TestCase,skipUnless

import numpy as np

from ..position.protocol import packet, prior, restore
from ..source import INDEX
from .study import BASE, PREVIOUS, claims, run, stability
from .transform import A, DUAL, forecasts, project, share


HERE = Path(__file__).parent


class ProjectTests(TestCase):
    def test_clean_fixed_point(self):
        # Three rows with respectively 128, 96 and 72 active counts.
        a = np.repeat([32.,24.,18.],4).reshape(1,3,4)
        q,cert = project(a)
        np.testing.assert_array_equal(q,a)
        self.assertEqual(cert["max_gap"],0.)
        for fraction in (0.,.5,1.):
            np.testing.assert_array_equal(share(a,fraction),a)
            np.testing.assert_array_equal(share(a*0,fraction),a*0)

    def test_interior_projection(self):
        z = np.full((1,3,4),128.)
        expected = z.reshape(1,12) @ (np.eye(12)-DUAL @ A)
        self.assertTrue((expected>0).all())
        actual,cert = project(z)
        np.testing.assert_allclose(actual.reshape(1,12),expected,rtol=0,atol=1e-12)
        self.assertLess(cert["max_gap"],1e-12)

    def test_boundary_projection(self):
        rng = np.random.default_rng(432)
        data = np.concatenate((np.eye(12).reshape(12,3,4)*248,
                               rng.integers(0,32,size=(512,3,4))*8))
        true,_ = project(data[::-1])
        q,cert = project(data)
        self.assertLess(cert["max_gap"],1e-7)
        self.assertLess(cert["max_residual"],1e-10)
        self.assertGreaterEqual(q.min(),0.)
        np.testing.assert_allclose(q.reshape(-1,12) @ A.T,0.,atol=1e-10)
        # Projection inequality relative to an arbitrary feasible target.
        lhs = ((q-true)**2+(q-data)**2).sum(axis=(1,2))
        rhs = ((data-true)**2).sum(axis=(1,2))
        self.assertTrue((lhs<=rhs+1e-7).all())
        for f in (0.,.5,1.):
            changed = share(q,f)
            np.testing.assert_allclose(changed.sum(axis=2),q.sum(axis=2))
            np.testing.assert_array_equal(changed[:,:,3],q[:,:,3])
            np.testing.assert_allclose(changed.reshape(-1,12) @ A.T,0.,atol=1e-10)

    def test_receipt_order_and_header(self):
        a = [packet(np.arange(12).reshape(3,4)*8,4,5,9)]
        b = [packet(np.eye(3,4,dtype=int)*240,4,5,9)]
        one,_ = forecasts(a,b,9)
        two,_ = forecasts(b,a,9)
        self.assertEqual(len(one),6)
        for k,(p,z) in one.items():
            np.testing.assert_array_equal(two[k][0],p)
            np.testing.assert_array_equal(two[k][1],z)
            self.assertAlmostEqual(float(p.sum()),1.)
        with self.assertRaises(ValueError):
            forecasts(a,b,8)

    def test_homogenization_counterexample(self):
        data = np.array([[[100,0,0,0],[0,100,0,0],[100,0,0,0]]])
        x,_ = project(data)
        target = INDEX[(0,1,0)]
        q = [prior(restore(share(x,f)))[0] for f in (0.,.5,1.)]
        self.assertEqual(q[0].argmax(),target)
        self.assertEqual(q[2].argmax(),INDEX[(0,0,0)])
        self.assertGreater(q[0][target],q[1][target])
        self.assertGreater(q[1][target],q[2][target])
        self.assertEqual(stability(np.stack(q)),dict(mode=2/3,unique=2,agreement=1/3))

    def test_malformed(self):
        for data in (np.full((1,3,4),-1.),np.full((1,3,4),np.nan),
                     np.zeros((1,3,9)),np.zeros((0,3,4))):
            with self.assertRaises(ValueError):
                project(data)


class RegressionTests(TestCase):
    def test_locked_comparators(self):
        old = json.loads(PREVIOUS.read_text())
        new = json.loads((HERE/"results.json").read_text())
        scores = new["scenarios"]["r0_b6"]["scores"]
        for m,panels in scores.items():
            original = old["fresh"]["panels"][m]
            for name,tag in ((BASE,"g4_q5_b6"),("position146","g9_q16_b0")):
                for d,values in original[tag].items():
                    self.assertEqual(values,panels[name][d])
        self.assertEqual(new["tests"],claims(scores))
        self.assertEqual(new["passed"],all(new["tests"].values()))
        for scenario in new["scenarios"].values():
            self.assertEqual(scenario["all_transmissions"],3*scenario["bytes_per_receiver"])

    @skipUnless(os.environ.get("MINI_TREE"),"public pinned archives required")
    def test_full(self):
        self.assertEqual(run(os.environ["MINI_TREE"]),json.loads((HERE/"results.json").read_text()))
