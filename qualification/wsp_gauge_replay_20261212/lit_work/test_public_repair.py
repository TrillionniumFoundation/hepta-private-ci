import json
import os
import unittest
from pathlib import Path
from public_repair import adam, analytical, choose, gate, torch_order
from qwen_audit import sparse_update
import numpy as np

class Invariants(unittest.TestCase):
    def test_gate(self):
        b=np.full(10,.5)
        x=b.copy()
        x[0]+=.1
        x[1]-=.02
        self.assertTrue(gate(b,x))
        x[1]-=.001
        self.assertFalse(gate(b,x))
        self.assertFalse(gate(b,b))

    def test_rollback(self):
        w=np.eye(10,dtype=np.float32)
        b=np.zeros(10)
        name,pair,*_=choose([('bad',-w,b)],(w,np.arange(10)),(w,b))
        self.assertFalse(name)
        np.testing.assert_array_equal(pair[0],w)
        np.testing.assert_array_equal(pair[1],b)

    def test_direction(self):
        w=np.arange(24,dtype='d').reshape(4,6)
        d=np.array([.5]*4)
        selected=[2,3]
        v=sparse_update(w,d,selected)
        self.assertEqual(np.linalg.matrix_rank(v-w),1)
        np.testing.assert_allclose(d@v[:,selected],-5*d@w[:,selected])
        np.testing.assert_array_equal(v[:,[0,1,4,5]],w[:,[0,1,4,5]])
        with self.assertRaises(ValueError):
            sparse_update(w,d,[1,1])

    def test_two_optimizers_respect_mask(self):
        rng=np.random.default_rng(42)
        h=rng.normal(size=(200,32)).astype('f')
        w=rng.normal(size=(10,32)).astype('f')
        y=np.arange(200)%10
        b=np.zeros(10,dtype='f')
        for stream in [analytical(h,y,w,b,7,True),adam(h,y,w,b,7)]:
            _,v,l=next(stream)
            np.testing.assert_array_equal(np.delete(v,7,0),np.delete(w,7,0))
            np.testing.assert_array_equal(l,b)
            self.assertFalse(np.array_equal(v[7],w[7]))

    def test_permutation(self):
        p=torch_order(np.random.RandomState(20261118),200)
        np.testing.assert_array_equal(np.sort(p),np.arange(200))

    def test_scores_against_public_reference(self):
        folder=Path(os.getenv('LIT_RESULTS','results'))
        z=json.loads((folder/'summary.json').read_text())
        for m in ['base','adam_row','damped_row','qp_row']:
            self.assertEqual(z[m]['archive_differences'],0)
        self.assertEqual(z['damped_row']['heldout'],9)
        self.assertEqual(z['adam_row']['heldout'],8)
        q=json.loads((folder/'qwen_audit.json').read_text())
        self.assertEqual(sum(v['written_bf16'] for v in q['sparse_patch'].values()),130188)
        self.assertAlmostEqual(q['math500']['gain_pp'],40.2,places=8)

if __name__=='__main__':
    unittest.main()
