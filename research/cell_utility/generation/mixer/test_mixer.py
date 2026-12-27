import unittest
import numpy as np

from ..data import project as assemble,VOCAB
from ..suffix import predictions,counts_by_order,keys
from .bank import project,experts
from .solver import loss,brier,moments,solution,gradients,mle,forward,init,iterative,hidden


class Mixer(unittest.TestCase):
    def setUp(self):
        a = assemble([[(0,b"aaaabc")]*50+[(0,b"zzzabe")]*4,[(1,b"ccaabb")]*100])
        b = assemble([[(1,b"aaaabc"),(1,b"aaaz")],[(1,b"zzzabe"),(1,b"aaaafd")]])
        self.table = counts_by_order(np.unique(keys(a),return_counts=True))
        self.query,self.weights = np.unique(keys(b),return_counts=True)
        self.f = project(self.table,self.query,self.weights,2)

    def test_bank(self):
        f = self.f
        p = predictions(self.table,self.query,1)
        np.testing.assert_allclose(f.base,p["skip"],rtol=1e-10)
        np.testing.assert_allclose(f.base+f.diff,p["primary"],rtol=1e-10)
        u = np.linspace(-1,2,len(f.x))
        x,b,d,_,_,_ = experts(self.table,self.query>>9)
        np.testing.assert_allclose(x,f.x[f.group])
        y = np.eye(VOCAB)[self.query&511]
        v = ((y-b-u[f.group,None]*d)**2).sum(axis=1)
        self.assertAlmostEqual(brier(f,u),float(v@f.weight/f.weight.sum()))
        self.assertLessEqual(brier(f,np.clip(u,0,1)),brier(f,u)+1e-12)

    def test_gradient(self):
        f = self.f
        w = init(f.x.shape[1],3)
        g = gradients(f,w)
        for matrix,derivative in zip(w,g):
            for k in range(matrix.size):
                step = 1e-5
                before = matrix.flat[k]
                matrix.flat[k] = before+step
                a = loss(f,forward(f.x,w)[1])
                matrix.flat[k] = before-step
                b = loss(f,forward(f.x,w)[1])
                matrix.flat[k] = before
                self.assertAlmostEqual((a-b)*np.log(2)/(2*step),derivative.flat[k],places=8)

    def test_optima(self):
        f = self.f
        m,r = moments(f)
        direct,gd = solution(m,r),iterative(m,r,10)
        def penalized(w):
            return brier(f,f.x@w)*f.weight.sum()+w@w
        self.assertLessEqual(penalized(direct),penalized(gd)+1e-12)
        def cost(a):
            return loss(f,np.full(len(f.x),a))
        self.assertLessEqual(cost(mle(f)),min(map(cost,np.linspace(0,1,51)))+1e-12)
        self.assertTrue(np.isfinite(loss(f,forward(f.x,hidden(f,3))[1])))

    def test_append(self):
        f = self.f
        full = f.append(f)
        a,b = moments(f)
        m,r = moments(full)
        np.testing.assert_allclose(m,2*a-np.eye(len(a)))
        np.testing.assert_allclose(r,2*b)
        self.assertEqual(int(full.group.max()),2*len(f.x)-1)
