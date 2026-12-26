from unittest import TestCase
import numpy as np
from scipy.sparse import csr_matrix
from .entry import (counts,learn,verify,merged,history,CONTEXT,K,steps,observed,
                    compare,replay,emission,PLANS)


class Switch(TestCase):
    def setUp(self):
        r = np.random.default_rng(11)
        self.x = r.integers(-2,3,size=(8,35))
        self.x[:,:K+1] = 0
        self.y = np.array([0,7,3,8,9,3,1,2])
        self.o = np.array([0,4,6,8])
        self.data = self.x,self.y,self.o
        self.mat = csr_matrix((np.ones(6),(np.array([0,1,1,2,3,4]),np.array([1,1,2,7,3,3]))),
                              shape=(8,CONTEXT))
        self.base = r.normal(size=(35,3)),r.normal(size=(4,K))

    def test_counts(self):
        n,a = counts(self.data,self.mat)
        self.assertEqual(n[0,1,0,7],1)
        self.assertEqual(n[1,2,7,3],1)
        self.assertEqual(n[0,0,10,9],1)
        self.assertEqual((a[3,1,8],a[3,0,9]),(1,1))
        self.assertEqual(verify([(n,a)]*6)["exits"],6)
        for mode in ("main","user","no_text","pooled"):
            b,w = learn((n,a),mode)
            self.assertTrue(np.isfinite(w).all())
            np.testing.assert_allclose(np.exp(b).sum(axis=-1),1)
            if mode=="no_text":
                self.assertFalse(np.any(w))

    def test_replay(self):
        stats = counts(self.data,self.mat)
        for mode in PLANS:
            model = learn(stats,mode)
            e = emission(model,self.mat)
            for t in (-50,0,50):
                out = replay(self.base,mode,model,e,self.x,self.o,t)
                ref,_,_ = observed(self.base,mode,model,e,self.data,t)
                compare(self.data,ref,out)
