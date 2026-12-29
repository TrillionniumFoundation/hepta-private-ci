import unittest
import numpy as np
import torch
from e2_cache import requests,rollout,initial,InitialStatePortfolio,manual,normalize_bank,terms
from e2_solve import normal,solve
from e2_compare import crosscheck,invariance,evaluate


class Audit(unittest.TestCase):
    def setUp(self):
        self.z = requests(np.random.default_rng(9).normal(size=(3,4,7)))
        self.model = InitialStatePortfolio(7,3,817).double()
        self.cache = rollout(self.model,self.z)
        self.w = initial(self.model)

    def test_gradient_in_original_model(self):
        for eta in (0,1):
            crosscheck(self.model,self.z,self.cache,self.w,eta)
            crosscheck(self.model,self.z,self.cache,-3*self.w,eta)
            evaluate(self.model,self.z,self.cache,self.w,eta)

    def test_normal(self):
        v = normal(self.cache,self.cache.log_weights.exp())
        self.assertLess(float(manual(self.cache,v,0)[1].norm()),1e-12)
        self.assertLess(float(terms(self.cache,v,0)[0]),float(terms(self.cache,self.w,0)[0]))

    def test_hidden_targets(self):
        invariance(self.model,self.z,self.cache)

    def test_descent_and_gradient(self):
        w,s = solve(self.cache,self.w,1,"direct")
        self.assertLess(s["objective"],float(manual(self.cache,self.w,1)[0]))
        crosscheck(self.model,self.z,self.cache,w,1)

    def test_train_only(self):
        x = np.random.default_rng(18).normal(size=(96,4,30))
        a = normalize_bank(x)
        x[64:] *= 7
        np.testing.assert_array_equal(a[:64],normalize_bank(x)[:64])


if __name__=="__main__":
    unittest.main()
