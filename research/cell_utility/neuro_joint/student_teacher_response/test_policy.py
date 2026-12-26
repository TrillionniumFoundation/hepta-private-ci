from unittest import TestCase

from . import policy as b

a,m,k,np = b.a,b.m,b.k,b.np


class Selection(TestCase):
    def test_order(self):
        self.assertEqual(b.best([0]*m.K),(-1,0,0))
        self.assertEqual(b.best([-5]*m.K),(-1,0,5))
        self.assertEqual(b.best([10,10,7,-3,-5,0,2]),(0,10,0))
        self.assertEqual(b.best([-1,-1,1,-1,0,2,8]),(6,8,6))

    def test_weights(self):
        probabilities = np.ones((m.P,a.COUNT),dtype=k.F)/a.COUNT
        rounded = b.rounded(probabilities)
        self.assertTrue((rounded.sum(axis=1)==k.SCALE).all())
        self.assertLessEqual(int(rounded.max()-rounded.min()),1)
        self.assertRaises(ArithmeticError,b.rounded,probabilities/2)

    def test_exact(self):
        weights = np.zeros((m.P,a.COUNT),dtype=np.int64)
        weights[:24,0] = k.SCALE
        weights[24:,95] = k.SCALE
        candidates = np.zeros((m.P,m.K,a.COUNT),dtype=np.uint32)
        for j in range(m.K):
            candidates[:,j] = j*a.VALUES
        result = b.forecast(weights,candidates,[3]*m.P)
        self.assertEqual(result["arms"],[6]*24+[-1]*24)
        self.assertEqual(result["value"],[6*a.VALUES*k.SCALE*2048]*24+[0]*24)
        self.assertEqual(result["nearest"][0]*2,result["value"][0])

    def test_observation(self):
        sample = np.random.default_rng(40).integers(0,5,size=(m.P,m.N))
        with k.library() as (fn,info):
            self.assertRaises(ArithmeticError,b.prefix,fn,sample)
            prior,weights,nearest = b.prefix(fn,sample[:,:m.B])
            sample[1:,:] = 0
            sample[0,m.B:] = 4
            other,alternate,chosen = b.prefix(fn,sample[:,:m.B])
        self.assertEqual(prior[0],other[0])
        self.assertTrue((weights[b.SOLO][0]==alternate[b.SOLO][0]).all())
        self.assertEqual(nearest[b.SOLO][0],chosen[b.SOLO][0])
        self.assertTrue((weights[b.POP]==alternate[b.POP]).all())
