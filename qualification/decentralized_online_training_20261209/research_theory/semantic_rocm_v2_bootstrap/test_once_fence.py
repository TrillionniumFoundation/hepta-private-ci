"""Zero-model reservation/crash/reentry tests; never uses real 80 data or paths."""
import concurrent.futures
import contextlib
import copy
import io
import json
from pathlib import Path
import os
import stat
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

sys.dont_write_bytecode=True
import semantic_bootstrap as b


class OnceFenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='synthetic-original80-once-')
        self.root=Path(self.tmp.name)
        self.parent_patch=patch.object(b,'OUTPUT_PARENT',str(self.root));self.parent_patch.start()
        self.contract={'once_only_fence':b.once_contract(),'wrapper_sha256':'1'*64,
                       'bundle_sha256':'2'*64,'execution_lock_sha256':'3'*64,'schema':b.CONTRACT_SCHEMA}
        self.output=self.root/'attempt_001';self.output.mkdir()

    def tearDown(self):
        self.parent_patch.stop();self.tmp.cleanup()

    def claim(self,output=None,contract=None):
        return b.claim_once(output or self.output,contract or self.contract,'4'*64)

    def second_output(self):
        second=self.root/'attempt_002';second.mkdir();return second

    def test_file_then_parent_fsync_precede_claim_return(self):
        actual=os.fsync;calls=[]
        def traced(fd):
            calls.append('directory' if stat.S_ISDIR(os.fstat(fd).st_mode) else 'file')
            return actual(fd)
        with patch.object(b.os,'fsync',traced):record=self.claim()
        self.assertEqual(calls,['file','directory'])
        self.assertTrue(record['durable_created_before_dispatch'])
        self.assertTrue(b.once_guard({'once_only_fence':record},self.contract))
        self.assertEqual(stat.S_IMODE(Path(record['path']).stat().st_mode),0o600)

    def test_new_attempt_and_new_bundle_cannot_reuse_namespace(self):
        record=self.claim();before=Path(record['path']).read_bytes()
        other=copy.deepcopy(self.contract);other['bundle_sha256']='5'*64
        with self.assertRaises(FileExistsError):self.claim(self.second_output(),other)
        self.assertEqual(Path(record['path']).read_bytes(),before)

    def test_failed_file_fsync_retains_marker_and_refuses_reentry(self):
        with patch.object(b.os,'fsync',side_effect=OSError('synthetic file fsync failure')):
            with self.assertRaises(OSError):self.claim()
        self.assertTrue((self.root/b.ONCE_MARKER_NAME).is_file())
        with self.assertRaises(FileExistsError):self.claim(self.second_output())

    def test_failed_parent_fsync_retains_marker_and_refuses_reentry(self):
        actual=os.fsync
        def fail_parent(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):raise OSError('synthetic parent fsync failure')
            return actual(fd)
        with patch.object(b.os,'fsync',fail_parent):
            with self.assertRaises(OSError):self.claim()
        self.assertTrue((self.root/b.ONCE_MARKER_NAME).is_file())
        with self.assertRaises(FileExistsError):self.claim(self.second_output())

    def test_two_concurrent_claimants_have_one_winner(self):
        second=self.second_output()
        def claim(output):
            try:self.claim(output);return 'reserved'
            except FileExistsError:return 'refused'
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            result=list(pool.map(claim,[self.output,second]))
        self.assertEqual(sorted(result),['refused','reserved'])

    def test_process_exit_after_durable_claim_blocks_other_attempt(self):
        code='''import os,sys,json
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import semantic_bootstrap as b
b.OUTPUT_PARENT=sys.argv[2]
c={'once_only_fence':b.once_contract(),'wrapper_sha256':'1'*64,'bundle_sha256':'2'*64,'execution_lock_sha256':'3'*64}
b.claim_once(Path(sys.argv[3]),c,'4'*64)
os._exit(77)
'''
        child=subprocess.run([sys.executable,'-I','-B','-c',code,str(b.HERE),str(self.root),str(self.output)],
                             capture_output=True,timeout=10)
        self.assertEqual(child.returncode,77,child.stderr.decode())
        value=json.loads((self.root/b.ONCE_MARKER_NAME).read_bytes())
        self.assertTrue(value['must_treat_as_potentially_consumed'])
        with self.assertRaises(FileExistsError):self.claim(self.second_output())

    def test_existing_symlink_is_refused_without_touching_target(self):
        target=self.root/'unrelated.txt';target.write_bytes(b'preserved')
        (self.root/b.ONCE_MARKER_NAME).symlink_to(target)
        with self.assertRaises(FileExistsError):self.claim()
        self.assertEqual(target.read_bytes(),b'preserved')

    def test_marker_mutation_is_not_a_complete_run(self):
        record=self.claim();Path(record['path']).write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'must remain unchanged'):
            b.once_guard({'once_only_fence':record},self.contract)

    def test_contract_cannot_choose_a_per_attempt_marker(self):
        other=copy.deepcopy(self.contract);other['once_only_fence']['marker_name']='attempt_002.once'
        with self.assertRaisesRegex(ValueError,'attempt-independent'):self.claim(contract=other)
        self.assertFalse((self.root/b.ONCE_MARKER_NAME).exists())

    def fake_main(self,output,execute,host):
        """Exercise real main/once ordering with a counted non-model sentinel."""
        args=['--bundle',str(self.root/'unused.zip'),'--expected-bundle-sha256','2'*64,
              '--expected-lock-sha256','3'*64,'--runtime-contract',str(self.root/'unused.json'),
              '--expected-runtime-contract-sha256','4'*64,'--out',str(output)]
        if execute:args.append('--execute')
        def unpack(bundle,package):
            package.mkdir();(package/'EXECUTION_LOCK.json').write_text('{}\n');return {'synthetic':True}
        fake_paths=types.SimpleNamespace(package_unchanged=lambda *a:True)
        fake_packing=types.SimpleNamespace(_unpack_bundle=unpack)
        captured=[]
        def finish(*a):
            record=a[8];captured.append(record);return 2 if record['failure'] else 0
        with patch.object(b,'validate_contract',lambda args:self.contract),\
             patch.object(b,'load_helpers',lambda c:(fake_paths,fake_packing)),\
             patch.object(b,'package_contract',lambda *a:None),\
             patch.object(b,'source_guard',lambda *a:True),\
             patch.object(b,'run_host',host),patch.object(b,'finish',finish),\
             contextlib.redirect_stdout(io.StringIO()):
            code=b.main(args)
        return code,captured[0]

    def test_preflight_does_not_reserve_or_dispatch(self):
        calls=[]
        code,record=self.fake_main(self.root/'preflight',False,lambda *a:calls.append(1))
        self.assertEqual(code,0);self.assertEqual(calls,[])
        self.assertFalse((self.root/b.ONCE_MARKER_NAME).exists())
        self.assertIsNone(record['once_only_fence'])

    def test_unknown_host_outcome_never_dispatches_second_attempt(self):
        calls=[]
        def fake_host(package,science,args,paths,contract,record):
            self.assertTrue(b.once_guard(record,contract))
            calls.append('synthetic sentinel; no model/native call')
            raise RuntimeError('synthetic lost outcome after dispatch boundary')
        first,rec1=self.fake_main(self.root/'execution_001',True,fake_host)
        second,rec2=self.fake_main(self.root/'execution_002',True,fake_host)
        self.assertEqual((first,second),(2,2));self.assertEqual(len(calls),1)
        self.assertTrue(rec1['once_only_fence']['durable_created_before_dispatch'])
        self.assertEqual(rec2['failure']['type'],'FileExistsError')


if __name__=='__main__':unittest.main(verbosity=2)
