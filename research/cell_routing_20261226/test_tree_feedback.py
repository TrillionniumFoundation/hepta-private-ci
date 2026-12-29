import unittest

import numpy as np
from tree_fit import Tree
from tree_feedback import ARMS,weights,update,flow,greedy,prefix,reference


class TestFeedback(unittest.TestCase):
    def setUp(self):
        t = Tree({32:1})
        self.models = []
        for i in range(3):
            w = np.full((1,30),1./64)
            w[0,2-i] = 35./64
            self.models.append((t,w))
        self.x = np.array([[0]*8,[1]*8,[2]*8,[0,1,2,0,1,2,0,1]])
        self.seed = prefix(self.models,self.x)

    def test_uniform_and_first(self):
        p = np.array([[.4,.2,.4],[.1,.3,.6]])
        np.testing.assert_array_equal(weights("uniform",p),np.full_like(p,1./3))
        np.testing.assert_array_equal(weights("first",p),[[1,0,0],[0,0,1]])

    def test_discount_uses_initial_not_last(self):
        u = np.array([[.2,.5,.3]])
        q = np.array([[.4,.3,.3]])
        x = np.array([[[.2,.8],[.5,.5],[.7,.3]]])
        expected = np.array([[.08,.15,.21]])/.44
        np.testing.assert_allclose(update("posterior",u,q,x,[0]),expected)
        np.testing.assert_allclose(update("discount",u,q,x,[0]),(expected+u)/2)

    def test_observed_does_not_modify_seed(self):
        before = [v.copy() for v in self.seed]
        y = {k:greedy(self.models,self.seed,k)[0] for k in ARMS}
        for answers in (self.x,(self.x+3)%29):
            reference(self.models,self.seed,answers)
            for a,b in zip(self.seed,before):
                np.testing.assert_array_equal(a,b)
            for k in ARMS:
                np.testing.assert_array_equal(greedy(self.models,self.seed,k)[0],y[k])

    def test_terminal_step_counted(self):
        for _,w in self.models:
            w[:] = 1./64
            w[0,-1] = 35./64
        y,path,dist,valid = greedy(self.models,self.seed,"posterior")
        self.assertEqual(int(y.min()),29)
        self.assertEqual(flow(dist,valid)["steps"],4)
        dist[:,2:,:] = np.full((3,),1./3)
        self.assertEqual(flow(dist,valid)["switches"],0)

    def test_mixed_lengths(self):
        dist = np.tile([.8,.1,.1],(2,9,1))
        dist[:,2:,:] = [.1,.8,.1]
        m = np.zeros((2,8),bool)
        m[0,:1] = True
        m[1,:2] = True
        info = flow(dist,m)
        self.assertEqual((info["steps"],info["switches"],info["any_change"]),(3,1,1))
        m[0,2] = True
        with self.assertRaises(ValueError):
            flow(dist,m)


if __name__=="__main__":
    unittest.main()
