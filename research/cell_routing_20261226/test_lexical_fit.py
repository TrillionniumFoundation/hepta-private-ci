import unittest

import numpy as np
from scipy.sparse import csr_matrix

from lexical_fit import PCG,cg,preconditioner,predict,iterative,check_objective


class LexicalFit(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(112)
        self.x = csr_matrix(np.column_stack([rng.integers(0,2,(170,23)),np.zeros(170),np.ones(170)]),
                            dtype=np.float64)
        self.y = rng.integers(0,2,170).astype(float)
        self.source = rng.integers(0,4,170)

    def test_preconditioners(self):
        x = self.x.toarray()
        rhs = np.arange(x.shape[1],dtype=float)
        for name in PCG:
            mat = np.diag(x.sum(0)+4.0)
            if name!="diagonal":
                ids = self.source if name=="service_mean" else np.zeros(len(x),int)
                for label in np.unique(ids):
                    group = x[ids==label]
                    s = group.sum(0)
                    mat += (np.outer(s,s)-np.diag(s**2))/len(group)
            got = preconditioner(self.x,self.source,name)(rhs)
            np.testing.assert_allclose(mat@got,rhs,atol=1e-10)

    def test_cg_bound(self):
        x = self.x.toarray()
        a = x.T@x+4*np.eye(x.shape[1])
        best = np.linalg.solve(a,x.T@self.y)
        for name in PCG:
            for k,p in cg(self.x,self.y,self.source,name,(1,4,16,32)):
                diff = p[0]-best
                diag = check_objective(self.x,self.y,p)
                self.assertLessEqual(diff@a@diff/2,diag["absolute"]+1e-10)
            np.testing.assert_allclose(p[0],best,atol=1e-10)

    def test_first_bp_update(self):
        k,p = next(iterative(self.x,self.y,self.source,"bp"))
        self.assertEqual(k,1)
        x = self.x.toarray()
        u = np.random.default_rng(528).normal(0,1/8,(x.shape[1],16))
        h = np.maximum(0,x@u)
        step = lambda grad:.01*grad/(np.abs(grad)+1e-8)
        w = step(x.T@self.y)
        v = step(h.T@self.y)
        u = u-step(4*u)
        target = x@w+np.maximum(0,x@u)@v
        np.testing.assert_allclose(predict("bp",self.x,p),target,atol=1e-11)

    def test_known_control(self):
        p = [np.zeros(self.x.shape[1])]
        self.assertTrue(np.all(predict("logistic60",self.x,p)==.5))
        with self.assertRaises(ValueError):
            preconditioner(self.x,self.source,"extra")
