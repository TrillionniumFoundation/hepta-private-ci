from pathlib import Path
from unittest import TestCase
import json

import numpy as np
from generation.teachers.fit import table
from . import cumulative as old
from .packed_cdf import collect,examples,oracle,wire


class PackedCDF(TestCase):
    def test_unpacked_equivalence(self):
        data=table([[bytes(range(256))],[b'xx',b'xxx',b'\x00z',b'\xff\xfe']])
        bank=old.index(old.levels(data))
        q=(np.r_[0,bank[5][2][::17]][:,None]*512+np.arange(257)).ravel()
        a=collect(bank,q)
        out=oracle(a)
        reference=old.reference(old.gather(bank,q+1))-old.reference(old.gather(bank,q))
        np.testing.assert_array_equal(out,reference)
        self.assertTrue((out.reshape(-1,257).sum(axis=1)==old.S).all())
        self.assertLessEqual(out.max(),old.S-256)
        self.assertEqual(len(wire(a[:3])),212)
        self.assertRaises(ValueError,wire,a[:0])
        self.assertRaises(ValueError,wire,np.zeros((4097,17),np.int64))
        self.assertRaises(ValueError,collect,bank,np.array([257]))
        self.assertRaises(ValueError,wire,-np.ones((1,17),np.int64))

    def test_limit_rows(self):
        raw,_,_,expected=examples()['valid']
        a=np.frombuffer(raw[8:],'<u4').reshape(-1,17).astype(np.int64)
        self.assertEqual(expected[2],1)
        self.assertTrue(all(1<=int(x)<=old.S-256 for x in expected))
        self.assertGreater(max(expected),2**32)
        self.assertEqual(max(oracle(a)),max(expected))
        self.assertEqual(int.from_bytes((old.S-256).to_bytes(5,'little'),'little'),old.S-256)
        self.assertRaises(OverflowError,old.S.to_bytes,5,'little')

    def test_budget_and_coverage(self):
        load=lambda k:json.loads(Path(__file__).with_name(k+'_results.json').read_bytes())
        base,v=load('cumulative'),load('packed_cdf')
        self.assertEqual(v['panels'].keys(),base['panels'].keys())
        self.assertEqual(v['smoke'],{k:x[2] for k,x in examples().items()})
        self.assertFalse(v['identity']['build']['fallback_used'])
        self.assertFalse(v['identity']['build']['python_emitter_used'])
        self.assertEqual(len(v['runs_ns']),3)
        for k,r in v['panels'].items():
            p=base['panels'][k]
            self.assertEqual(r['queries']['rows'],p['queries'])
            self.assertEqual(r['targets'],p['targets'])
            self.assertEqual(r['tickets'],64*257*2)
            self.assertEqual(r['alphabet']['rows'],64*257)
            self.assertAlmostEqual(r['loss'],p['loss'],places=11)
            for field in ('queries','alphabet'):
                a=r[field]
                self.assertEqual(a['bytes_in'],68*a['rows']+8*a['batches'])
                self.assertEqual(a['bytes_out'],5*a['rows'])
        for field in ('bytes_in','bytes_out'):
            cost=sum(x['queries'][field] for x in v['panels'].values())
            self.assertLessEqual(cost*2,sum(x['transmitted'][field] for x in base['panels'].values()))
