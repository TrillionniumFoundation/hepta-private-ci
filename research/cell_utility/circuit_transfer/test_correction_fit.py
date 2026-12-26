from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest

import numpy as np

import correction_fit as h
import correction_value as v
import correction_text as t


class EditValue(unittest.TestCase):
    def test_game(self):
        for phase in v.PHASES:
            self.assertGreater(v.net(v.price([0,1,2],[0,1,2],phase)),
                               v.net(v.price([0,1,2],[2,2,2],phase)))
        self.assertEqual(v.net(v.price([0,1,2],[2,2,2],18)),F(1151,1600))
        self.assertEqual(v.net(v.price([0,1,2],[0,1,2],18)),F(1191,1600))

    def test_inputs(self):
        all_rows = sum((t.examples(k,t.ALL) for k in t.PANELS),[])
        self.assertEqual(len({row.text for row in all_rows}),480)
        self.assertEqual([sum(r.teacher==j for r in all_rows) for j in range(3)],[160]*3)
        self.assertFalse(set(t.examples("train",t.SOURCES))&set(t.examples("selection",("air",))))

    @unittest.skipUnless(os.environ.get("TINY"),"model not present")
    def test_gradients(self):
        e = h.Engine(Path(os.environ["TINY"]))
        a = e.examples(t.examples("train",("shop",))[:12])
        z = e.examples(t.examples("train",("hotel",))[:6])
        sys = h.stats(a,e.u,e.labels)
        d = h.solve(sys,z.x,1.,.01)
        n,g,r = sys
        deriv = (g@d-r)/n+z.x.T@(z.x@d)/len(z.y)+.01*g.trace()/(n*len(g))*d
        self.assertLess(abs(deriv).max(),1e-10)
        _,grad = h.p.backward(a,e.u,z.x,d,1.)
        ray = grad/np.linalg.norm(grad)
        def loss(dx):
            return h.p.backward(a,e.u,z.x,d+dx*ray,1.)[0]
        self.assertAlmostEqual((loss(1e-6)-loss(-1e-6))/2e-6,np.sum(grad*ray),places=5)
        self.assertTrue(np.all(e.w+e.materialize(d)==(e.w.astype("<f4")+d.astype("<f4"))))

    def test_threshold(self):
        z = np.array([[1.,3.,4.,7.],[4.,0.,0.,1.],[1.,1.,2.,0.]])
        n = np.array([0,1,2])
        np.testing.assert_equal(h.live(z,n,2)[1],[2,0,2])
        np.testing.assert_equal(h.live(z,n,3)[1],[2,2,2])
