from fractions import Fraction as F
from unittest import TestCase
import numpy as np
from .solve import positive,packet,scalar,RIDGE,certify


class FixedSystem(TestCase):
    def test_positive(self):
        positive([[F(1),F(1,4)],[F(1,4),F(1)]])
        for q in (((1,1),(1,1)),((1,2),(2,1)),((2,1),(0,1)),((-1,0),(0,-1))):
            with self.assertRaises(ValueError):
                positive(q)

    def test_scalar(self):
        rng = np.random.default_rng(427)
        x = rng.normal(size=(68,49))
        g,h = x.T@x/68,rng.normal(size=(49,3))
        raw = packet(g,h)
        work,dst = scalar(raw)
        self.assertEqual((len(raw),len(work),len(dst)),(68696,13144,1272))
        self.assertEqual(dst,work[-len(dst):])
        full = np.frombuffer(dst,dtype="<f8").reshape(3,53)
        self.assertFalse(full[:,49:].any())
        got = full[:,:49]
        expected = np.linalg.solve(g+np.eye(49)*RIDGE,h).T
        np.testing.assert_allclose(got,expected,rtol=1.e-11,atol=1.e-12)
        self.assertLess(certify(g,h,got)["unconstrained_gap_upper"],1.e-18)
        with self.assertRaises(ValueError):
            certify(g,h,got+.001)
