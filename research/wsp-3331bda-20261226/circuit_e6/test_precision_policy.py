from test_results import read,unittest
from refine import *
class Budget(unittest.TestCase):
    def test_enforced(self):
        for group,options in read('refine')['results'].items():
            for mode,r in options.items():
                self.assertEqual(r['bytes'],8*r['fp16']+16*r['fp32'])
                self.assertEqual(r['fp16'],r['n']*(0 if mode=='all32' else 32))
                self.assertLessEqual(r['fp32'],r['n']*(32 if mode=='all32' else 2))
                self.assertEqual(r['bad'],0)
                self.assertEqual(r['checked'],r['generated']*64)
                if group!='single':
                    self.assertEqual(r['generated'],0)
    def test_inconsistent(self):
        rng=np.random.default_rng(89)
        p=permuted(rng)
        x=rng.normal(size=(6,85))
        y=net(p,x)
        mismatch=(y[0]+1).astype(np.float32)
        self.assertEqual(quantized.solve(p,x,y.astype(np.float16),[(0,mismatch)]),(None,0))
    def test_meter(self):
        rng=np.random.default_rng(99)
        p=permuted(rng)
        q,_=inject(rng,p,'b1')
        x=rng.normal(size=(32,85))
        paid=[]
        def teacher(v,d):
            paid.append((len(v),d))
            return net(p,v).astype(d)
        fit_mixed(q,x,teacher,'active',rng.permutation(32))
        self.assertEqual(paid[0],(32,np.float16))
        self.assertLessEqual(len(paid),3)
        self.assertTrue(all(k==(1,np.float32) for k in paid[1:]))
if __name__=='__main__':
    unittest.main()
