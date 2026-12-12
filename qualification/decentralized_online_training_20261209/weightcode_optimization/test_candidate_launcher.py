"""Zero-model tests of identity and terminal-failure boundaries only."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode=True
import run_candidate as c


class CandidateGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='synthetic-weightcode-guard-');self.root=Path(self.tmp.name)
        self.source=self.root/'source';self.source.mkdir()
        self.hf=self.root/'hf';self.hf.mkdir()
        self.program=self.root/'candidate.py';self.program.write_text('# synthetic; never executed\n')
        self.baseline=self.root/'baseline.json';self.baseline.write_bytes(b'{"synthetic": true}\n')
        self.delta=self.root/'baseline.npz';self.delta.write_bytes(b'synthetic bytes; never loaded')
        self.calls=[]

    def tearDown(self):self.tmp.cleanup()

    def run_fake(self,execute=False,action=None,source_effect=None):
        out=self.root/'out'
        args=['--source-root',str(self.source),'--hf-root',str(self.hf),'--program',str(self.program),'--out',str(out)]
        original=(None,None,None)
        if execute:
            args+=['--execute','--expected-launcher-sha256',c.digest(Path(c.__file__).read_bytes()),
                   '--original-update-record',str(self.baseline),'--original-deltas',str(self.delta),
                   '--expected-original-update-record-sha256',c.digest(self.baseline.read_bytes())]
            original=({'synthetic':True},self.baseline.read_bytes(),self.delta.read_bytes())
        def fake_execute(args,pins,record,*unused):
            self.calls.append('zero-model sentinel');record['execution_complete']=True
            if action:action(args,record)
        kwargs={'side_effect':source_effect} if source_effect is not None else {'return_value':{'fixed':'source'}}
        with patch.object(c,'verify_source',**kwargs),patch.object(c,'verify_inputs',return_value={'fixed':'hf'}),\
             patch.object(c,'original_record',return_value=original),patch.object(c,'execute',fake_execute),\
             contextlib.redirect_stdout(io.StringIO()):
            code=c.main(args)
        return code,json.loads((out/'CANDIDATE_RESULT.json').read_bytes())

    def test_default_preflight_has_zero_dispatch(self):
        code,record=self.run_fake()
        self.assertEqual(code,0);self.assertTrue(record['preflight_complete'])
        self.assertFalse(record['execution_complete']);self.assertEqual(self.calls,[])

    def test_post_success_source_change_forces_failure(self):
        code,record=self.run_fake(True,source_effect=[{'fixed':'source'},{'changed':'source'}])
        self.assertEqual(code,2);self.assertFalse(record['execution_complete'])
        self.assertIn('original_source_unchanged',[x['step'] for x in record['post_guard_failures']])
        self.assertEqual(len(self.calls),1)

    def test_post_success_original_delta_change_forces_failure(self):
        def change(args,record):args.original_deltas.write_bytes(b'changed synthetic baseline')
        code,record=self.run_fake(True,change)
        self.assertEqual(code,2);self.assertFalse(record['execution_complete'])
        self.assertIn('actual_original_record_and_deltas_unchanged',[x['step'] for x in record['post_guard_failures']])

    def test_primary_failure_preserved_without_retry(self):
        def fail(args,record):raise RuntimeError('synthetic dispatch failure')
        code,record=self.run_fake(True,fail)
        self.assertEqual(code,2);self.assertFalse(record['execution_complete'])
        self.assertEqual(record['failure']['message'],'synthetic dispatch failure')
        self.assertEqual(len(self.calls),1)

    def test_bit_identity_rejects_equal_values_with_different_dtype_and_signed_zero(self):
        import numpy as np
        base={'x':np.array([0.0,1.0],dtype=np.float32)}
        self.assertTrue(c.arrays_bit_equal(base,{'x':base['x'].copy()}))
        self.assertFalse(c.arrays_bit_equal(base,{'x':base['x'].astype(np.float64)}))
        self.assertFalse(c.arrays_bit_equal(base,{'x':np.array([-0.0,1.0],dtype=np.float32)}))

    def test_only_program_identity_may_differ(self):
        a={'program_file':'old.py','program_sha256':'1'*64,'inputs_sha256':{'old.py':'1'*64,'params.npz':'2'*64}}
        b={'program_file':'new.py','program_sha256':'3'*64,'inputs_sha256':{'new.py':'3'*64,'params.npz':'2'*64}}
        self.assertEqual(c.program_independent_inputs(a),c.program_independent_inputs(b))
        b['inputs_sha256']['unexpected.npy']='4'*64
        self.assertNotEqual(c.program_independent_inputs(a),c.program_independent_inputs(b))


if __name__=='__main__':unittest.main(verbosity=2)
