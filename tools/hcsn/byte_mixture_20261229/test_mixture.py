from .issue import bayes,GRID,mix,lock,METHODS,DOC
from .judge import contrast
import numpy as np
import json,base64,unittest,hashlib

class Cases(unittest.TestCase):
    def test_geometry(self):
        self.assertEqual(GRID.shape,(165,4))
        self.assertTrue(np.allclose(GRID.sum(1),1.))
        self.assertEqual(len(set(map(tuple,GRID))),165)
        self.assertEqual(float(GRID.min()),1/516)

    def test_explicit(self):
        p=np.random.default_rng(47).uniform(.01,1,(9,7))
        x,t,proof=mix(p)
        q=p[:,:4]@GRID.T
        joint=q.cumprod(0)
        masses=np.r_[1.,joint.mean(1)]
        self.assertTrue(np.allclose(masses[1:]/masses[:-1],t[:,METHODS.index('grid')]))
        self.assertLess(proof['max_excess'],np.log(165))
        self.assertTrue(np.allclose(np.exp(x[1,4:8]*8),q[0]@GRID/q[0].sum(),rtol=1.e-6))
        self.assertTrue(np.all(x[0,:4]==0))
        self.assertAlmostEqual(t[2,METHODS.index('bayes')],float((p[0,:4]*p[1,:4])@p[2,:4]/(p[0,:4]@p[1,:4])))

    def test_prefix(self):
        p=np.random.default_rng(427).uniform(1.e-6,1,(384,7))
        x,a,_=mix(p)
        for j in [0,1,10,64,190,383]:
            q=p.copy()
            q[j:]=.25
            z,c,_=mix(q)
            self.assertTrue(np.array_equal(x[:j+1],z[:j+1]))
            self.assertTrue(np.array_equal(a[:j],c[:j]))

    def test_cover(self):
        p=np.array([[.1,.5,.8,.3],[.5,.1,.25,.8]])
        z,posterior,proof=bayes(p)
        self.assertAlmostEqual(z.prod(),p.prod(0).mean())
        self.assertTrue(np.allclose(posterior[1],p[0]/p[0].sum()))
        self.assertLess(proof['max_excess'],np.log(4))
        for val in [0.,-1.,2.,np.inf,np.nan]:
            p[0,0]=val
            with self.assertRaises((RuntimeError,ValueError,AssertionError)):bayes(p)
    def test_frozen_weights(self):
        data=json.loads((DOC/'PATCHES.json').read_bytes())
        rec=json.loads((DOC/'SCORES.json').read_bytes())
        self.assertEqual(rec['tensors'],784)
        self.assertSetEqual(set(data),{'0.1B','0.5B','1B'})
        for key,w in data.items():
            a=rec['architectures'][key]
            packed=base64.b64decode(w,validate=True)
            self.assertEqual(len(packed),16*(a['width']+1))
            self.assertEqual(hashlib.sha256(packed).hexdigest(),a['patch_sha'])
    def test_gate(self):
        a=np.zeros(15)
        self.assertTrue(contrast(a,a+.01)['passed'])
        self.assertFalse(contrast(a,a+1.e-7)['passed'])
        self.assertFalse(contrast(a,np.array([1.]*10+[0.]*5))['passed'])
        self.assertFalse(contrast(a,np.array([.1]*11+[-.269]*4))['passed'])
    def test_held(self):
        meta=lock()
        self.assertEqual(len(meta['panel']),60)
        self.assertEqual(len(set(r['entry'] for r in meta['panel'])),60)
        self.assertEqual(len(set(r['group'] for r in meta['panel'])),15)

if __name__=='__main__':unittest.main()
