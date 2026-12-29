import unittest
from collections import Counter
from itertools import product
import numpy as np
from suffix_train import features
from tree_fit import Tree
from tree_score import matrices,score
from tree_mix import Bank,initial,run_stage,types,verify_regret,consume,laws,combine


class MixTest(unittest.TestCase):
    def setUp(self):
        self.texts = [bytes([a,b])*12 for a in range(3) for b in range(4)]
        self.counts = [Counter(f for x in self.texts[:k] for f in features(x)) for k in (3,6,9)]
        self.stage = [Bank(c) for c in self.counts]

    def test_coefficients(self):
        t = Tree({32:1,33:3})
        p = types(t)
        self.assertAlmostEqual(float(p[0,2]),(2./30)/6)
        self.assertAlmostEqual(float(p.sum()),1.)

    def test_independent_scale(self):
        y,z = matrices(self.texts)
        history = []
        for k in (1,2):
            s,g,proof = run_stage([self.stage]*k,y,z,history)
            verify_regret(proof)
            if k==1:
                np.testing.assert_array_equal(s["A"],s["C"])
            for tag in ("B","C"):
                np.testing.assert_allclose(s[tag][:,:2],s["A"][:,:2],atol=1e-12)
            trees = [Tree(c) for c in self.counts]
            ref,_ = score([(t,t.solve(8.)) for t in trees],self.texts)
            np.testing.assert_allclose(s["joint8S"],ref)

    def test_step_reset_marginal(self):
        base = np.array([.2,.8])
        pred = np.array([[.8,.2],[.5,.5],[.2,.8]])
        mass = base[None,:].copy()
        hit = 1.
        for p in pred:
            hit *= float(mass[0]@p)
            mass = consume(mass,p[None,:],base,True)
        total = 0.
        for i,j,k in product(range(2),repeat=3):
            a = base[i]*pred[0,i]
            b = ((31*(i==j)+base[j])/32)*pred[1,j]
            c = ((31*(j==k)+base[k])/32)*pred[2,k]
            total += a*b*c
        self.assertAlmostEqual(total,hit)

    def test_short_context(self):
        p = laws([self.stage],np.array([1,1+1024]),3).reshape(2,4,4,30)
        np.testing.assert_array_equal(p[0,3],p[1,3])
        np.testing.assert_allclose(p.sum(axis=3),1.)


if __name__=="__main__":
    unittest.main()
