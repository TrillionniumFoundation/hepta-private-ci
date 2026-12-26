import unittest
from study import *
class TestBench(unittest.TestCase):
    def test_gauge(self):
        r=np.random.default_rng(71)
        x=r.normal(size=(25,85))
        for _ in range(10):
            p=permuted(r)
            np.testing.assert_allclose(net(p,x),net(BASE.network,x),atol=1.e-13,rtol=0)
    def test_strict_mutation(self):
        r=np.random.default_rng(137)
        p=permuted(r)
        for k in CLASSES:
            q,points=inject(r,p,k)
            self.assertEqual(len(points),sum(np.count_nonzero(p[key]!=q[key]) for key in p))
            self.assertEqual(len(points),int(k in KEYS)+2*int(k=='double'))
            if k in KEYS:
                key,idx=points[0]
                child,_=apply(q,(key,idx,float(p[key][idx])))
                for t in p:
                    np.testing.assert_array_equal(child[t],p[t])
        with self.assertRaises(AssertionError):
            apply(p,('b1',(-1,),0.))
    def test_tangent(self):
        rng=np.random.default_rng(362)
        p=permuted(rng)
        x=rng.normal(size=(64,85))
        for k in ('w2','b2'):
            q,_=inject(rng,p,k)
            child,_=apply(q,tangent(q,x,net(p,x)))
            np.testing.assert_allclose(net(child,x),net(p,x),atol=1.e-12,rtol=0)
    def test_mask(self):
        for z in [np.zeros(4),np.array([-1.,-1.,2.,3.])]:
            self.assertNotEqual(int(action(z,np.array([1,1,1,0,1,1],bool))),3)
if __name__=='__main__':
    unittest.main()
