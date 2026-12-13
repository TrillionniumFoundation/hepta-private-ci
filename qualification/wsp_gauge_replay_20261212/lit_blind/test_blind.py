import unittest
import numpy as np
from planner import labels,proposals
from summarize import generate,read

class BlindChecks(unittest.TestCase):
    def test_healthy_rejection(self):
        y=np.repeat(np.arange(10),20)
        c,_=labels(np.eye(10)[y],y)
        for method in ['half_recall','direction','low_output']:
            self.assertEqual(c[method],-1)
    def test_equal_bidirectional_error(self):
        y=np.repeat(np.arange(10),20)
        p=y.copy()
        p[y==1]=2
        p[y==2]=1
        c,_=labels(np.eye(10)[p],y)
        self.assertEqual(c['direction'],-1)
        self.assertEqual(c['low_output'],-1)
    def test_single_failure(self):
        y=np.repeat(np.arange(10),20)
        p=y.copy()
        p[y==1]=2
        c,_=labels(np.eye(10)[p],y)
        self.assertEqual(c['direction'],1)
    def test_invariance(self):
        rng=np.random.default_rng(2)
        h=np.maximum(0,rng.normal(size=(200,32)))
        h[:,3]=0.
        w=rng.normal(size=(10,32))
        b=rng.normal(size=10)
        y=np.repeat(np.arange(10),20)
        s=2.**rng.integers(-4,5,size=32)
        for (_,u),(_,v) in zip(proposals(h,y,w,b,2,True),proposals(h*s,y,w/s,b,2,True)):
            np.testing.assert_allclose(u,v*s,rtol=1e-10,atol=1e-10)
    def test_archive(self):
        generate()
        p={r['method']:r for r in read('primary.csv')}
        self.assertEqual(p['direction']['correct'],'75')
        self.assertEqual(p['direction']['false_alarm'],'0')
        self.assertEqual(p['direction']['gain_us'],p['oracle']['gain_us'])
        self.assertEqual(p['direction']['test_pass_us'],'61')

if __name__=='__main__':
    unittest.main()
