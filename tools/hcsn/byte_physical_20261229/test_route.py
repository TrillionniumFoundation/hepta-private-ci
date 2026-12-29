from .issue import credit,load,static,reference,lock,need,METHODS,DOC,Experts
from .judge import contrast
from pathlib import Path
import numpy as np
import json,base64,unittest,hashlib

class Cases(unittest.TestCase):
    def test_explicit(self):
        p=np.array([[.5,.25,.25,.5],[.4,.5,.6,.3],[.1,.8,.9,.2]])
        x,t=credit(p)
        q=31/32*(p[0]/p[0].sum())+1/128
        self.assertAlmostEqual(t[1,METHODS.index('share')],float(q@p[1]))
        self.assertTrue(np.allclose(np.exp(x[1,4:8]*8),q,rtol=1.e-6))
        self.assertTrue(np.all(x[0,:4]==0))
        self.assertAlmostEqual(t[2,METHODS.index('bayes')],float((p[0]*p[1])@p[2]/(p[0]@p[1])))
    def test_prefix(self):
        p=np.random.default_rng(427).uniform(1.e-6,1,(384,4))
        x,a=credit(p)
        for j in [0,1,10,64,190,383]:
            q=p.copy()
            q[j:]=.25
            z,c=credit(q)
            self.assertTrue(np.array_equal(x[:j+1],z[:j+1]))
            self.assertTrue(np.array_equal(a[:j],c[:j]))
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
        a=np.zeros(10)
        self.assertTrue(contrast(a,a+.01)['passed'])
        self.assertFalse(contrast(a,a+1.e-7)['passed'])
        self.assertFalse(contrast(a,np.array([1.]+[0.]*9))['passed'])
        self.assertFalse(contrast(a,np.array([.1]*8+[-.39]*2))['passed'])
    def test_held(self):
        meta=lock()
        self.assertEqual(len(meta['books']),16)
        for r in meta['books']:
            z=sorted(r['physical']+r['event'])
            self.assertTrue(all(b>=a+385 for a,b in zip(z,z[1:])))

if __name__=='__main__':unittest.main()
