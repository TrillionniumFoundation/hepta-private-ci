"""Data, numerical and durable handoff checks, including failure cases."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
from .panel import panel
from .successor import edit,metric,decide,patched,rolling,customize
from .run import RESEARCH,BASE,IDENTITY
from .trial import write_weights
from .native import Native

OUT=RESEARCH/'hcsn_owner_tick_20261228'


class Owner(unittest.TestCase):
    def test_source(self):
        files={p.name:p.read_text() for p in BASE.glob('*.rs')}
        key='model.rs'
        self.assertEqual(hashlib.sha256((BASE.parent/'rust_consume_20261228'/key).read_bytes()).hexdigest(),
                         IDENTITY[key])
        original=files['host.rs']
        variant=customize(files)
        self.assertIn('transfer(&mut store',variant['host.rs'])
        self.assertEqual(files['host.rs'],original)
        with self.assertRaises(ValueError):
            customize(variant)

    def test_panel(self):
        p=panel(json.loads((OUT/'raw.json').read_bytes()))
        self.assertEqual(p,json.loads((OUT/'panel.json').read_bytes()))
        self.assertEqual(len(p),12)
        used=[q for q in p if 'y' in q]
        self.assertEqual(len(used),11)
        self.assertTrue(all(sorted(set(q['t']))==q['t'] and len(q['y'])==16 for q in used))
        ids={i for q in used for i in q['run_ids']}
        self.assertEqual(len(ids),16*11)
        for p in RESEARCH.glob('hcsn_*_20261228/**/panel.json'):
            if p.parent==OUT or p.parent.name not in ['reserve','hcsn_online_cell_20261228','hcsn_frequency_transfer_20261228']:
                continue
            self.assertTrue(ids.isdisjoint(i for q in json.loads(p.read_bytes()) for i in q['run_ids']))

    def test_identical_parent_prefix(self):
        q=np.arange(16*32,dtype='<i8').reshape(16,32)
        h=rolling(q[:8])
        q[8:]*=-1
        self.assertEqual(h,rolling(q[:8]))
        q[0,31]+=1
        self.assertNotEqual(h,rolling(q[:8]))
        self.assertNotEqual(h,rolling(q[7::-1]))

    def test_temporal_admission(self):
        y=[1,1,0,1]
        better=[1,1,0,1]
        old=[.3]*4
        self.assertTrue(decide(old,better,y)[0])
        self.assertFalse(decide(old,old,y)[0])
        self.assertFalse(decide(better,old,y)[0])
        self.assertFalse(decide([.56]*4,[0.,0.,0.,1.],[0]*4)[0])
        self.assertEqual(metric([-1.,2.],[0,1]),[0.,0.])
        with self.assertRaises(ValueError):
            decide(old,old+[0],y)

    def test_changes_only_one_row(self):
        with tempfile.TemporaryDirectory() as td:
            tmp=Path(td)
            d=1024
            records={i:(np.full((4,d),i+1,'<f4'),np.full(4,.5,'<f4')) for i in range(7)}
            original=write_weights(records,tmp/'parent')
            w,b=records[2]
            for successes in range(5):
                child,_=edit((w,b),[1]*successes+[0]*(4-successes))
                check,changed,_=patched(tmp/'parent',tmp/f'out{successes}',(w,b),child,d)
                self.assertEqual(changed,d+int(successes!=2))
                self.assertEqual(check,write_weights({**records,2:child},tmp/f'other{successes}'))
            self.assertEqual(hashlib.sha256((tmp/'parent').read_bytes()).hexdigest(),original)
            with self.assertRaises(ValueError):
                patched(tmp/'parent',tmp/'bad',(w*2,b),child,d)

    def test_native(self):
        with tempfile.TemporaryDirectory() as tmp:
            native=Native(tmp)
            for d in [1024,2048,2560]:
                w=np.linspace(-.01,.01,d,dtype='<f4')
                w[:2]=[0.,-0.]
                for s in range(5):
                    result=native.apply(w,.5,s)
                    self.assertEqual(result[:-1].tobytes(),(w/np.float32(2)).tobytes())
                    self.assertEqual(result[-1],np.float32((s+4)/12))
            for bad in [np.inf,np.nan,np.nextafter(np.float32(0),np.float32(1)),np.finfo(np.float32).tiny]:
                w[4]=bad
                with self.assertRaises(ValueError):
                    native.apply(w,.5,0)
            for bad in [-1,True,5,.1]:
                with self.assertRaises(ValueError):
                    native.apply(np.ones(1024,'<f4'),.5,bad)

    def test_receipts(self):
        payload=json.loads((OUT/'native.json').read_bytes())
        self.assertEqual(sum(r['tensors'] for r in payload['results']),784)
        self.assertEqual(len({r['weight_sha256'] for row in payload['results'] for r in row['rows']}),15)
        self.assertEqual(payload['build']['source_sha256'],hashlib.sha256((BASE/'edit.hepta').read_bytes()).hexdigest())
        ref={r['size']:r for r in map(json.loads,(RESEARCH/'hcsn_role_contract_20261228/logits.jsonl').read_text().splitlines())}
        owners=[json.loads(line) for k in ('small.jsonl','large.jsonl') if (OUT/k).exists()
                for line in (OUT/k).read_text().splitlines()]
        self.assertEqual(len(owners),3)
        self.assertEqual({r["size"] for r in owners},{"0.1B","0.5B","1B"})
        for row in owners:
            a=ref[row['size']]
            self.assertEqual((a['weight'],a['inputs'],a['logit_sha256']),
                             (row['weights'],row['inputs'],row['logit_sha256']))
            self.assertEqual([r['seq'] for r in row['ticks']],list(range(1,17)))
            self.assertEqual(len({r['pin'] for r in row['ticks']}),16)
            self.assertEqual([row[k] for k in ['forwards','comparisons','abstain','authority']],[16,448,16,0])
            self.assertEqual(row['aborted_cas'],1)
            self.assertEqual(len(row['recover_rejections']),4 if row['size']=='0.1B' else 0)
