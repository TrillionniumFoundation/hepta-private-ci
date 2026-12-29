"""Offline integrity and arithmetic tests. No issue or label access."""
import json
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from deploy_reference import read_weights
from batches import HERE, model, verify, contract as c
from field import Field, Patch
from isolated import conservative
from lexicon import encode


class TestField(unittest.TestCase):
    def test_identity_and_invalid_data(self):
        f=Field(np.eye(2,dtype='f'),'first',2)
        g=Field(np.eye(2,dtype='f'),'second',2)
        for op in (g.patch(0,[1,2]), Patch(f.owner,0,b'broken'),
                   Patch(f.owner,-1,None),Patch(f.owner,1,np.full(2,np.inf,'f').tobytes())):
            with self.assertRaises(ValueError):
                f.materialize([op])
        for row in ([np.nan,0],[1,1j],[1,17]):
            with self.assertRaises(ValueError):
                f.patch(1,row)
        with self.assertRaises(ValueError):
            f.apply(np.ones((2,2),'f'),np.array([-2,0]),[])

    def test_signed_zero_and_selective_delete(self):
        f=Field(np.eye(2,dtype='f'),'first',2)
        raw=np.array([[-0.,-0.],[1.,-0.],[-0.,3.]],'f')
        s=np.array([-1,0,1])
        ledger=[f.patch(0,[1.,0.]),f.patch(1,[0.,1.]),f.patch(0,None)]
        result=f.apply(raw,s,ledger)
        self.assertEqual(result[:2].tobytes(),raw[:2].tobytes())
        self.assertTrue(np.signbit(result[2,0]))
        self.assertEqual(result[2,1],4.)
        self.assertEqual(f.apply(raw,s,ledger+[f.patch(1,None)]).tobytes(),raw.tobytes())

    def test_slot_causality(self):
        examples=c.cases()
        full=c.slots(examples)
        for k in range(1,5):
            short=c.slots([x[:k] for x in examples])
            np.testing.assert_array_equal(short,full[:,:k])
        for i,x in enumerate(examples):
            for t,value in enumerate(x):
                found=[c.ROUTES[v] for v in x[:t] if v in c.ROUTES]
                eligible=(value==c.FOCUS and found and not set(x[:t])&c.STOP)
                self.assertEqual(full[i,t],found[-1] if eligible else -1)

    def test_collision_and_partial_guard(self):
        p=['test','did','fail']
        q=['test','didn','t','fail']
        self.assertEqual(encode(p),encode(q))
        self.assertNotEqual(conservative(p),conservative(q))
        self.assertTrue(conservative(['test','wouldn','t','fail']))

    def test_evidence_and_isolation(self):
        verify()
        path=HERE/'results'
        columns=read_weights(path)
        self.assertEqual(columns.shape,(16,3))
        receipt=json.loads((path/'isolation.json').read_bytes())
        self.assertEqual(receipt['prefixes_sha256'],model.sha(path/'prefixes.npz'))
        with np.load(path/'fields.npz',allow_pickle=False) as a, np.load(
                path/'prefixes.npz',allow_pickle=False) as b:
            routes=a['scopes']
            lens=a['lengths']
            np.testing.assert_array_equal(routes,c.slots(c.cases()))
            live=np.arange(routes.shape[1])<lens[:,None]
            off=live&(routes==-1)
            self.assertEqual(b['base'][off].tobytes(),b['chosen'][off].tobytes())
            self.assertEqual(int(off.sum()),3517)
            ii,jj=np.where(routes>=0)
            self.assertEqual(b['single'][routes[ii,jj],ii,jj].tobytes(),
                             b['chosen'][ii,jj].tobytes())
            self.assertEqual(len(ii),793)
            idx=(np.arange(len(lens)),lens-1)
            self.assertEqual(a['conditional_outputs'].tobytes(),b['mixed'][idx].tobytes())

    def test_pred_neighbour(self):
        x,s=c.pred_events()
        self.assertEqual(s[-2:,-1].tolist(),[0,-1])
        self.assertEqual(np.count_nonzero(x[-2]!=x[-1]),1)
        with np.load(HERE/'results/fields.npz',allow_pickle=False) as a:
            expected=a['pred_original'].copy()
            expected[:,:,8][s==0]-=1/16
            self.assertEqual(expected.tobytes(),a['pred_targeted'].tobytes())
            self.assertEqual(np.count_nonzero(a['pred_columns']),1)

    def test_rollback_and_hashes(self):
        path=HERE/'results'
        data=json.loads((path/'results.json').read_bytes())
        for name,h in data['files'].items():
            p=path/name if name.endswith('.npz') else HERE/name
            self.assertEqual(model.sha(p),h)
        patches=data['semantic']['patches']
        for name,other in [('all_cleared','parent'),('repeated','proposal')]:
            for key in ('columns','controls','final_f64'):
                self.assertEqual(patches[name][key],patches[other][key])


if __name__=='__main__':
    unittest.main()
