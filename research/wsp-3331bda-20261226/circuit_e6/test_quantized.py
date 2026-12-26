import unittest
from study import *
import quantized as q

class Intervals(unittest.TestCase):
    def test_intersection(self):
        x=np.array([[0.,1.,-1.],[0.,2.,-2.]])
        lo=np.array([.0625,.125])
        cand=list(q.intersect(x,lo,lo))
        self.assertEqual(set(cand),{(1,65536,65536),(2,-65536,-65536)})
    def test_quantization_boundary(self):
        for dt in [np.float16,np.float32]:
            v=np.array([.0,.125,-.5],dtype=dt)
            l,u=q.bins(v)
            self.assertTrue((l<v).all() and (u>v).all())
            self.assertTrue(np.array_equal((l*.5+u*.5).astype(dt),v))
    def test_synthetic(self):
        r=np.random.default_rng(32312)
        x=r.normal(size=(64,85))
        p=permuted(r)
        ref=net(p,x)
        for _ in range(8):
            for k in KEYS:
                t,loc=inject(r,p,k)
                for dt in [np.float16,np.float32]:
                    _,boxes,n=q.candidates(t,x,ref.astype(dt))
                    key,idx=loc[0]
                    d=int(round((p[key][idx]-t[key][idx])*q.S))
                    self.assertTrue(any(j==key and ix==idx and lo<=d<=hi for j,ix,lo,hi in boxes))
                    prop,m=q.solve(t,x,ref.astype(dt))
                    self.assertEqual(m,n)
                    if prop is not None:
                        self.assertEqual(prop[:2],(key,idx))
                        self.assertAlmostEqual(prop[2],p[key][idx])
if __name__=='__main__':
    unittest.main()
