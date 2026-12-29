"""Fixture-consistency checks independent of the native test harness."""
from copy import deepcopy
import json
import unittest
import verify

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=verify.data()
        cls.patch=verify.rawpatch()
    def test_exact_tree(self):
        self.assertEqual(verify.witness.verify(self.doc),self.doc['names'])
    def test_exact_patch(self):
        verify.checkpatch(self.doc,self.patch)
    def test_exact_summary(self):
        self.assertEqual(verify.evaluate(self.doc,self.patch),json.loads((verify.D/'result.json').read_text()))
    def test_files(self):
        verify.check_files()
    def test_different_parent(self):
        d=deepcopy(self.doc)
        d['parent']='0'*40
        with self.assertRaises(ValueError):verify.evaluate(d,self.patch)
    def test_different_code(self):
        d=deepcopy(self.doc)
        d['current']['leaves'][d['names'][-1]]+='\n'
        with self.assertRaises(ValueError):verify.witness.verify(d)
    def test_missing_changed_path(self):
        d=deepcopy(self.doc)
        d['names'].pop()
        with self.assertRaises(ValueError):verify.witness.verify(d)
    def test_patch_incomplete(self):
        with self.assertRaises(ValueError):verify.checkpatch(self.doc,self.patch[:-10])
    def test_backtrace(self):
        import validate_retry
        d=validate_retry.backtrace(self.doc)
        self.assertEqual([x['index'] for x in d['attempts']],[5,8,10])
    def test_original_timing_source(self):
        prefix='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
        name=prefix+'tests.rs'
        baseline=(verify.D/'tests.rs').read_bytes()
        verify.witness.retained(self.doc,{name:baseline})
        with self.assertRaises(ValueError):verify.witness.retained(self.doc,{name:baseline+b'\n'})
    def test_original_admission(self):
        d=deepcopy(self.doc)
        path='trillionnium/crates/trnm-data-availability/src/cell/discovery/directory.rs'
        d['current']['leaves'][path]=d['current']['leaves'][path].replace('discovery committed readback','different')
        with self.assertRaises(ValueError):verify.contract.check(d)
    def test_extra_test(self):
        d=deepcopy(self.doc)
        d['attempts']+=d['attempts'].splitlines()[0]+'\n'
        d['sha']=verify.sha(d['attempts'].encode())
        with self.assertRaises(ValueError):verify.attempts(d)
    def test_changed_native_output(self):
        d=deepcopy(self.doc)
        d['logs']['client-test-13.log']+='\n'
        with self.assertRaises(ValueError):verify.attempts(d)
    def test_missing_restart_flag(self):
        d=deepcopy(self.doc)
        rows=[json.loads(t)for t in d['attempts'].splitlines()]
        rows[12]['argv'].remove('--ignored')
        d['attempts']=''.join(json.dumps(r)+'\n'for r in rows)
        d['sha']=verify.sha(d['attempts'].encode())
        with self.assertRaises(ValueError):verify.attempts(d)
    def test_changed_status(self):
        d=deepcopy(self.doc)
        rows=[json.loads(t)for t in d['attempts'].splitlines()]
        rows[-1]['rc']=101-rows[-1]['rc']
        d['attempts']=''.join(json.dumps(r)+'\n'for r in rows)
        d['sha']=verify.sha(d['attempts'].encode())
        with self.assertRaises(ValueError):verify.attempts(d)
if __name__=='__main__':unittest.main()
