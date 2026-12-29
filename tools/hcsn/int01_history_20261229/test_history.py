"""Mutate actual historical evidence while retaining the native integration's original tests."""
import copy
import os
from pathlib import Path
import unittest

import verify_history as h


class History(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo=Path(os.environ.get('HCSN_ROOT','.'))
        item,tree=h.sources(cls.repo,None,None,None,None,None)
        cls.obs,plan,_=h.fresh(cls.repo,tree,item)
        reference=h.native.reference('SMALL',plan,cls.obs)
        cls.rows,steps=h.native.decode(cls.obs,reference,16)
        cls.abi=list(h.native.abi_rows('0.1B',steps,steps=16))

    def test_receipt(self):
        self.assertEqual(h.verify(self.repo),h.read(h.OUT/'CHECK.json'))

    def test_historical_frame_order(self):
        rows=copy.deepcopy(self.rows)
        rows[0],rows[1]=rows[1],rows[0]
        with self.assertRaisesRegex(ValueError,'historical states'):
            h.history_check(self.obs,rows)

    def test_remove_low_bit(self):
        rows=copy.deepcopy(self.rows)
        row=rows[55]
        row['trace_q61'][2]=str(int(row['trace_q61'][2])^1)
        with self.assertRaisesRegex(ValueError,'historical states'):
            h.history_check(self.obs,rows)

    def test_checkpoint_identity(self):
        rows=copy.deepcopy(self.rows)
        rows[20]['checkpoint']=rows[22]['checkpoint']
        with self.assertRaisesRegex(ValueError,'historical states'):
            h.history_check(self.obs,rows)

    def test_history_batches(self):
        for key,bad in [('groups',[64,48]),('negative',['duplicate']),('negative_vectors',0),
                        ('positive_vectors',[30]),('native_range',[301,391]),('generation',2)]:
            obs=copy.deepcopy(self.obs)
            obs['history'][0][key]=bad
            with self.subTest(k=key),self.assertRaises(ValueError):
                h.history_check(obs,self.rows)

    def test_substitute_prior_disk(self):
        obs=copy.deepcopy(self.obs)
        obs['history'][1]['disk']=obs['history'][0]['disk']
        with self.assertRaisesRegex(ValueError,'final witness'):
            h.history_check(obs,self.rows)

    def test_stale_invocation_log(self):
        prior=h.native.observed(self.repo,'SMALL')[0]['native']
        with self.assertRaisesRegex(ValueError,'replay order'):
            h.native.audit_schedule(prior,self.abi,history_scans=3)


if __name__=='__main__':
    unittest.main()
