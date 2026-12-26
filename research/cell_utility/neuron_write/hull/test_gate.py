import numpy as np
import unittest
from .gate import projection, exhaustive, make_row


class Faces(unittest.TestCase):
    def test_small_reference(self):
        rng = np.random.default_rng(20261225)
        for n in range(1,9):
            for d in (1, 3, 8, 11):
                for offset in (0, .5, 3):
                    x = rng.normal(size=(n,d))+offset
                    q, w, _ = projection(x)
                    self.assertLessEqual(np.linalg.norm(q-exhaustive(x)),1e-8)
                    self.assertGreaterEqual(min(w),0.)
                    self.assertAlmostEqual(w.sum(),1.)
                    np.testing.assert_allclose(q,w@x,atol=1e-12)

    def test_degenerate(self):
        x = np.array([[-1.,0.],[-1.,0.],[2.,0.],[2.,0.]])
        self.assertLess(np.linalg.norm(projection(x)[0]),1e-12)
        self.assertRaises(ArithmeticError,make_row,np.ones((7,3)),np.ones(3),np.zeros(3),8)
        self.assertRaises(ValueError,make_row,np.ones((7,3)),np.zeros(3),np.zeros(3),8)
        self.assertRaises(ValueError,projection,np.array([[0.,np.nan]]))

    def test_normalization(self):
        x = np.array([[1,0],[1,1],[1,2],[1,3],[-1,0],[-4,3]],float)
        row, cert = make_row(x,[2,-1],[.1,2.],8)
        np.testing.assert_allclose(row,[8,0,0],atol=1e-12)
        self.assertAlmostEqual(cert["normal_norm"],16.)
        self.assertAlmostEqual(cert["worst_negative"],-8.)
