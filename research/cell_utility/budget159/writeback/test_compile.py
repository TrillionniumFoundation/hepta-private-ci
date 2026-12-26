from unittest import TestCase
import numpy as np
from .compile import solve


class LeastSquares(TestCase):
    def test_exact_and_null(self):
        x = np.eye(49)[:3]
        d = np.array([[1.,2,3],[0,1,0],[4,1,1]])
        v = solve(x,d,20,"direct")
        np.testing.assert_allclose(x@v.T,d)
        self.assertTrue((v[:,3:]==0.).all())
        self.assertLess(np.linalg.norm(v),np.linalg.norm(v+np.eye(3,49,5)))

    def test_duplicate_design(self):
        x = np.ones((2,49))
        d = np.array([[0.,0,0],[1,0,0]])
        v = solve(x,d,1,"direct")
        np.testing.assert_allclose(x@v.T,[[.5,0,0]]*2)
        for method in ("bias","adam","direct"):
            y = solve(x,d,.05,method)
            self.assertLess(np.linalg.norm(y),.05)
            self.assertLess(np.linalg.norm(x@y.T-d),np.linalg.norm(d))

    def test_zero_and_unknown(self):
        x = np.ones((2,49))
        d = np.zeros((2,3))
        for method in ("bias","adam","direct"):
            self.assertFalse(solve(x,d,1,method).any())
        with self.assertRaises(ValueError):
            solve(x,d,1,"missing")
