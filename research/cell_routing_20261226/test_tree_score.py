import unittest
from collections import Counter
import numpy as np
from suffix_train import features,EOS
from suffix_route import Model
from tree_fit import Tree
from tree_score import score,generate,assimilate


class Causal(unittest.TestCase):
    def setUp(self):
        self.train = [b"\x00\x00\x02\x01",b"\x03\x01\x03\x00\x04",b"\x03\x01\x02"]
        self.sources = [Counter(features(s)) for s in self.train]
        self.cells = [Tree(s) for s in self.sources]

    def test_topdown(self):
        for t,counts in zip(self.cells,self.sources):
            m = Model(counts)
            w = t.forward()
            np.testing.assert_array_equal(t.keys,m.keys)
            h = np.array([0,1,2,33,3076,321,111111,491529])
            for j in range(10):
                np.testing.assert_allclose(w[t.index(h,j)],m.predict(h,j),rtol=1e-15,atol=0.)

    def test_no_future(self):
        test = [b"\x01\x00"*9,b"\x03\x01"*12,b"\x02"*16]
        original = [s[:8]+bytes([28])*10 for s in test]
        models = [(t,t.solve(8.)) for t in self.cells]
        a,u = score(models,test)
        b,v = score(models,original)
        np.testing.assert_array_equal(u,v)
        self.assertFalse(np.array_equal(a,b))
        for i,s in enumerate(test):
            single,solo = score(models,[s])
            np.testing.assert_allclose(a[i],single[0],atol=1e-14,rtol=0.)
            np.testing.assert_array_equal(u[:,i],solo[:,0])

    def test_mixture_log_identity(self):
        text = b"\x01\x00\x02\x03"*5
        models = [(t,t.solve(8.)) for t in self.cells]
        observed = score(models,[text])[0][0,0]
        singles = [score([m],[text])[0][0,0] for m in models]
        n = len(text)+1
        expected = -np.log(np.mean(np.exp(-n*np.array(singles))))/n
        self.assertAlmostEqual(observed,expected,places=13)

    def test_absorbing_eos_and_ties(self):
        t = Tree({32+EOS:1})
        answer = generate([(t,t.solve(1.))],np.zeros(1,dtype=np.int64),np.ones((1,1)))
        np.testing.assert_array_equal(answer[:,0],[EOS]*8)
        s = Tree({32+3:2,32+4:2})
        y = generate([(s,s.solve(1.))],np.zeros(2,dtype=np.int64),np.ones((2,1)))
        np.testing.assert_array_equal(y,np.full((8,2),3))


if __name__=="__main__":
    unittest.main()
