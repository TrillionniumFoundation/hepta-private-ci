import unittest
import numpy as np

from .online import route,stepwise,logpath,experts,K


class Online(unittest.TestCase):
    def test_direct(self):
        rng = np.random.default_rng(92)
        p = rng.dirichlet(np.ones(5),size=(17,K+1))
        y = rng.integers(5,size=17)
        size = np.array([1,4,7,1,4])
        label = np.array([0,0,0,1,1])
        ranks = np.stack([rng.permutation(K) for _ in range(2)])
        q = p[np.arange(len(p)),:,y]
        for full in (False,True):
            costs,late,report,_ = route(q,np.arange(17),label,size,ranks,full,True)
            at = 0
            for i,n in enumerate(size):
                each = hold = 0.
                for _ in range(n):
                    model,prior = experts(p[at].T,np.tile(ranks[label[i]],(5,1)),full)
                    if at==0 or at==12:
                        u = prior[0]
                    if _==0:
                        frozen = u.copy()
                    pred,after = stepwise(model.T,u)
                    each -= np.log2(pred[y[at]])
                    hold -= np.log2(frozen@model[y[at]])
                    u = after[y[at]]
                    at += 1
                self.assertAlmostEqual(each,costs[i],places=11)
                self.assertAlmostEqual(hold,late[i],places=11)
            self.assertLessEqual(report["guard"]["max_violation"],1e-8)

    def test_stable_long_sequence(self):
        c = np.tile([3.,3000.,1.],(400,1))
        u = np.array([[.5,.375,.125]])
        losses,w,s = logpath(c,u,np.zeros(len(c),int))
        self.assertAlmostEqual(losses.sum(),400+np.log(8))
        other = c.copy()
        other[5:] *= 3
        a,b,_ = logpath(other,u,np.zeros(len(c),int))
        np.testing.assert_array_equal(losses[:5],a[:5])
        np.testing.assert_array_equal(w[:6],b[:6])
        self.assertLessEqual(s["largest_regret_bits"],3+1e-8)
