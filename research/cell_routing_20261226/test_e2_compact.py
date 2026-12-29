import math
import unittest
import numpy as np
import torch
from e2_cache import requests,initial,InitialStatePortfolio,rollout,manual,objective
from e2_compact import compact,evaluate,system,hvp,collect,scatter
from e2_newton import solve
from e2_compare import crosscheck


class SharedPaths(unittest.TestCase):
    def setUp(self):
        self.model = InitialStatePortfolio(7,3,77).double()
        self.train = requests(np.random.default_rng(13).normal(size=(4,4,7)))
        self.full = rollout(self.model,self.train)
        self.tab = compact(self.full)
        self.w = initial(self.model)

    def test_transpose(self):
        a = torch.randn(self.tab.y.shape[:-1],dtype=torch.float64)
        b = torch.randn(self.tab.logp.shape,dtype=torch.float64)
        torch.testing.assert_close(collect(self.tab,a).dot(b),(a*scatter(self.tab,b).squeeze(-1)).sum())

    def test_wrong_equivalence_class(self):
        # For request 0, mode 2 is hidden and reading mode 0 cannot alter it.
        self.full.x[2,1,0] += .01
        with self.assertRaises(ValueError):
            compact(self.full)

    def test_risk_and_mean(self):
        for eta in (0,1):
            for w in (self.w,-3*self.w):
                v,g,p,_ = evaluate(self.tab,w,eta)
                orig = manual(self.full,w,eta)
                for a,b in zip((v,g,p),orig,strict=True):
                    torch.testing.assert_close(a,b,rtol=1e-12,atol=1e-13)

    def test_covariance(self):
        delta = torch.randn_like(self.w)
        for start in (self.w,1.3*self.w):
            _,_,p,err = evaluate(self.tab,start)
            b = system(self.tab,p)[0]
            full = hvp(self.tab,err,p,b,delta)
            original = torch.autograd.functional.hvp(lambda w:objective(self.full,w,1),start,delta)[1]
            torch.testing.assert_close(full,original,rtol=1e-11,atol=1e-12)
            self.assertGreater(float((delta*(full-b.bmm(delta))).sum()),0.)

    def test_joint(self):
        # Equal marginal costs 0,1 on each of two slots, opposite couplings.
        def risk(pair):
            return math.log(sum(math.exp(a+b) for a,b in pair)/len(pair))
        self.assertGreater(risk([(0,0),(1,1)]),risk([(0,1),(1,0)]))

    def test_solvers(self):
        for method in ("mean","newton","tilt","white"):
            w,item = solve(self.tab,self.w,method)
            if method=="tilt":
                # This fixture is a reproducible counterexample to universal
                # convergence within the frozen 100-step budget.
                self.assertEqual(item["status"],"budget")
                self.assertEqual(item["steps"],100)
                self.assertGreater(item["gradient"],.01)
                self.assertLess(item["objective"],.851)
            else:
                self.assertEqual(item["status"],"precision")
            crosscheck(self.model,self.train,self.full,w,int(method!="mean"))
            if method=="white":
                self.assertEqual(item["closures"],item["backward_calls"]+item["reused"])


if __name__=="__main__":
    unittest.main()
