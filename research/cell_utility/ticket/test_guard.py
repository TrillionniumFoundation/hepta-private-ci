import unittest

import numpy as np
from scipy import sparse

from .guard import CONTEXT, collapse, solve


class Guard(unittest.TestCase):
    def test_unknown_history(self):
        x = np.zeros((11,CONTEXT+36))
        x[np.arange(11),CONTEXT+np.arange(11)] = .5
        z = collapse(sparse.csr_matrix(x)).toarray()
        self.assertTrue(np.array_equal(z[:7],x[:7]))
        self.assertTrue(np.all(z[7:10]==x[0]))
        self.assertTrue(np.array_equal(z[10],x[10]))

    def test_solver(self):
        rng = np.random.default_rng(115)
        x = np.column_stack([rng.normal(size=(100,10)),np.ones(100)])
        y = rng.integers(0,10,100)
        for a,reg in [(x,64),(sparse.csr_matrix(x),1)]:
            w,d = solve(a,y)
            target = np.eye(10)[y,7:]
            gram = x.T@x+np.diag([reg]*10+[0])
            compare = np.linalg.solve(gram,x.T@target)
            np.testing.assert_allclose(w,compare,atol=1e-6)
            self.assertLess(max(d["residual"]),1e-6)
