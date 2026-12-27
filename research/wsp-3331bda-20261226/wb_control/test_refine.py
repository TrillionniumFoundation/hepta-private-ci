import unittest,os
from refine import *
class Extra(unittest.TestCase):
    def test_scalar(self):
        rng=np.random.default_rng(1953)
        for _ in range(128):
            x=rng.normal(size=(6,9));w=rng.normal(size=6)
            step=one_entry(x,w)
            if step is None:
                self.assertFalse(np.any(w>0.))
                continue
            u,j=step
            y=x.copy();y[j]+=u
            self.assertGreaterEqual((w@np.maximum(0,y)).min(),MARGIN-1.e-10)
            for k in range(len(w)):
                for direction in (-1,1):
                    if abs(u)<1.e-9:continue
                    y=x.copy(); y[k]+=direction*.999*abs(u)
                    self.assertLess((w@np.maximum(0,y)).min(),MARGIN)
    def test_zero_and_adverse(self):
        self.assertIsNone(one_entry(np.array([[1.,2.]]),np.array([0.])))
        x=np.array([[2.,3.],[1.,1.]])
        step,j=one_entry(x,np.array([-3.,2.]),goal=1.)
        self.assertEqual(j,0)
        self.assertAlmostEqual(step,1./3-3.)
    def test_rank(self):
        rng=np.random.default_rng(812)
        for k in (1,2,4,8):
            e=abs(rng.normal(size=(max(k//2,1),k)))
            d=rng.normal(size=e.T.shape)
            t=cg(e,d)
            self.assertTrue(np.allclose(t,decoder(e,d)[0]['full'],atol=1.e-8))
    def test_summary(self):
        r=json.loads((HERE/'refined.json').read_bytes())
        for k,v in r['pins'].items():self.assertEqual(digest(HERE/k),v)
        for h,stats in r['horizon'].items():
            for key in ('b','bp_identity','bp_zero','sparse','dense'):
                x=stats[key]
                self.assertEqual(x['all_actions'],128)
                self.assertEqual(x['storage_flips'],0)
            self.assertEqual(stats['b']['fallback'][2],0)
            self.assertLessEqual(stats['b']['words'][2],10)
            self.assertGreater(stats['b']['minimum_gap'][0],1.)
        for k,x in r['superposition'].items():
            self.assertEqual(x['cg']['floor_hits'],128)
            self.assertEqual(x['factors']['numerical_rank'][2],1.)
    def test_seed(self):
        root=os.environ.get('WEIGHTBENCH_DIR')
        if not root:self.skipTest('set WEIGHTBENCH_DIR')
        N,E=sources(Path(root))
        self.assertEqual(roll(E,64,4)['b']['misses'],0)
        self.assertEqual(lowrank(N,64,8)['cg']['floor_hits'],1)
if __name__=='__main__':unittest.main()
