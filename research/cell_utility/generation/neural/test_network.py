import unittest
import numpy as np
from .network import chunks,run,score,init,history


class Backprop(unittest.TestCase):
    def setUp(self):
        self.w = init(6,alphabet=3,width=2,hidden=5,dtype=np.float64)
        self.x = np.array([[0,1,0,1,0],[3,3,3,1,0],[3,0,1,0,2]])
        self.y = np.array([2,0,1])
        self.count = np.array([1,3,18])

    def test_gradient(self):
        w,x,y = self.w,self.x,self.y
        f = self.count/self.count.sum()
        l,g = run(w,x,y,f)
        self.assertAlmostEqual(float(l@f),float(score(w,x,y)@f)*np.log(2))
        for p,t in zip(w,g):
            for j in range(p.size):
                d = 1e-5
                z = p.flat[j]
                p.flat[j] = z+d
                u = run(w,x,y)@f
                p.flat[j] = z-d
                v = run(w,x,y)@f
                p.flat[j] = z
                self.assertAlmostEqual((u-v)/(2*d),t.flat[j],places=8)

    def test_repetitions(self):
        _,t = run(self.w,self.x,self.y,self.count)
        i = np.repeat(np.arange(3),self.count)
        j,k = chunks(self.count)
        for ids,weights in ((i,np.ones(len(i))),(j,k)):
            _,g = run(self.w,self.x[ids],self.y[ids],weights)
            for a,b in zip(t,g):
                np.testing.assert_allclose(a,b,atol=1e-12)
        self.assertEqual(k.tolist(),[1,3,16,2])

    def test_no_target(self):
        ids = np.array([1,2,3,4,5,0])
        packed = sum(int(a)<<(9*(5-j)) for j,a in enumerate(ids))
        x = history(np.array([packed,packed+256]))
        np.testing.assert_array_equal(x,np.tile(ids[:5],(2,1)))

    def test_conditional_mass(self):
        x = self.x.repeat(3,axis=0)
        y = np.tile(np.arange(3),3)
        v = run(self.w,x,y).reshape(3,3)
        np.testing.assert_allclose(np.exp(-v).sum(axis=1),1)
