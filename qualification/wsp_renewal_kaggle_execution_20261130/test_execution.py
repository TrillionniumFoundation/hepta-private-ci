import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import assemble
import owner

ROOT=Path(__file__).resolve().parent
OUTPUT=ROOT/"CONTROL_OUTPUT"
PROTOCOL="16f2304d4a8817743dd93bbd223c11bcbda3f221edc6d2ac7f8a836bfd7bf6e9"
PREFIX='''import os,sys,resource,json,time,subprocess
from pathlib import Path
assert resource.getrlimit(resource.RLIMIT_CPU)==(480,485)
assert resource.getrlimit(resource.RLIMIT_FSIZE)==(134217728,134217728)
assert len(os.sched_getaffinity(0))==1
assert all(os.environ[k]=='1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'))
r=Path('retained');r.mkdir()
(r/'CURRENT_WORLD.bin').write_bytes(b'manufactured-prefix')
'''

def fixture(case):
    if case=='failure':return (PREFIX+'raise RuntimeError("manufactured failure after durable prefix")\n').encode()
    if case=='timeout':return (PREFIX+'time.sleep(60)\n').encode()
    if case=='orphan':return (PREFIX+'pid=os.fork()\nif pid==0:time.sleep(60);os._exit(0)\nos._exit(0)\n').encode()
    body=PREFIX+'''subprocess.run([sys.executable,'-B','-c','print("manufactured compiler child")'],check=True)
with Path('over_old32MiB.bin').open('xb') as f:
 for _ in range(33):f.write(b'x'*(1<<20))
for i in range(29):(r/f'GROUP_{i:02}.frames').write_bytes(b'CONTROL')
(r/'LEDGER.jsonl').write_bytes(b'{}\\n')
(r/'MANIFEST.json').write_text(json.dumps(dict(complete=True,worlds=[dict(index=i)for i in range(512)],cloud_setup=dict(stage='ALL512_SCIENTIFIC_CALLS_COMPLETED'))))
'''
    if case=='unexpected':body+="(r/'unexpected.bin').write_bytes(b'reject this extra member')\n"
    return body.encode()

class Execution(unittest.TestCase):
    def run_case(self,case):
        target=OUTPUT/case;target.mkdir(parents=True,exist_ok=False)
        output=target/'output';output.mkdir();scratch=Path(tempfile.mkdtemp(prefix='hepta-kaggle-control-'))
        raw=fixture(case);config=dict(mode='MANUFACTURED_CONTROL',ordinal=0,request_id='control-'+case,
            original_code=assemble.pin(raw),scientific_protocol_sha256=PROTOCOL,control_wall=.2 if case=='timeout'else 3)
        capsule=assemble.build(config,raw)
        # Preserve the exact production bootstrap and override only the owned test paths.
        suffix=b'\nrun(json.loads(';position=capsule.rfind(suffix);assert position>=0
        text=capsule.decode();text=text[:position]+text[position:].replace('))\n',
            '),output='+repr(str(output))+',scratch='+repr(str(scratch))+')\n',1)
        script=target/'MANUFACTURED_PROVIDER.py';script.write_text(text)
        with (target/'provider.stdout').open('xb')as out,(target/'provider.stderr').open('xb')as err:
            p=subprocess.run([sys.executable,'-B',str(script)],stdout=out,stderr=err,timeout=20)
        self.assertEqual(p.returncode,0,(target/'provider.stderr').read_text())
        final=json.loads((output/'BOOTSTRAP_RESULT.json').read_bytes());own=json.loads((output/'owner/OWNER_RESULT.json').read_bytes())
        manifest=json.loads((output/'KAGGLE_MANIFEST.json').read_bytes())
        paths={f['path']for f in manifest['files']}
        actual={p.relative_to(output).as_posix()for p in output.rglob('*')if p.is_file()}-{'KAGGLE_MANIFEST.json'}
        self.assertEqual(paths,actual)
        for item in manifest['files']:
            b=(output/item['path']).read_bytes();self.assertEqual(assemble.pin(b),{k:item[k]for k in ('bytes','sha256')})
        self.assertFalse(final['scientific_qualified']);self.assertFalse(own['owner_qualified'])
        self.assertTrue(final['owner_reaped']);self.assertFalse(final['owner_timed_out'])
        self.assertTrue(own['process']['scientific_cost_complete']);self.assertTrue(own['process']['cleanup_certain'])
        return final,own,output
    def test_complete_real_group_and33MiB(self):
        f,o,p=self.run_case('success');self.assertTrue(o['scientific_complete']);self.assertEqual(o['process']['terminal'],'SUCCEEDED')
        self.assertEqual(len(o['retention']),32);self.assertGreater(f['waited_owner_cpu_seconds'],0)
    def test_original_failure_prefix(self):
        f,o,p=self.run_case('failure');self.assertFalse(o['scientific_complete']);self.assertEqual(o['process']['child_exit_code'],1)
        self.assertEqual((p/'retained/CURRENT_WORLD.bin').read_bytes(),b'manufactured-prefix')
    def test_timeout_complete_reap_prefix(self):
        f,o,p=self.run_case('timeout');self.assertEqual(o['process']['terminal'],'TIMED_OUT')
        self.assertEqual((p/'retained/CURRENT_WORLD.bin').read_bytes(),b'manufactured-prefix')
    def test_real_orphan_is_failed_and_reaped(self):
        f,o,p=self.run_case('orphan');self.assertEqual(o['process']['terminal'],'FAILED');self.assertTrue(o['process']['orphan_receipts'])
    def test_extra_member_refused(self):
        f,o,p=self.run_case('unexpected');self.assertIn('unexpected retained member',o['delivery_error']);self.assertFalse(o['scientific_complete'])
    def test_actual_whole_source_rejected_before_fork(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d);code=root/'code.py';code.write_bytes(b'raise AssertionError("must never execute")\n')
            config=dict(mode='FROZEN_ORIGINAL',ordinal=0,request_id='source-negative',original_code=assemble.pin(code.read_bytes()),scientific_protocol_sha256=PROTOCOL)
            with self.assertRaisesRegex(ValueError,'unchanged original whole code'):
                owner.execute(config,code,ROOT/'owned_group.py',root/'work',root/'output')
            self.assertFalse((root/'work').exists())
    def test_pidfd_open_failure_preserves_real_owner_prefix(self):
        target=OUTPUT/'pidfd_fault';target.mkdir(parents=True,exist_ok=False)
        output=target/'output';output.mkdir();scratch=Path(tempfile.mkdtemp(prefix='hepta-kaggle-fault-'))
        raw=fixture('failure');config=dict(mode='MANUFACTURED_CONTROL',ordinal=0,request_id='control-pidfd-fault',
            original_code=assemble.pin(raw),scientific_protocol_sha256=PROTOCOL,control_wall=3)
        import ast
        capsule=json.loads(ast.parse(assemble.build(config,raw)).body[-1].value.args[0].args[0].value)
        stub=b"import pathlib,sys,time\np=pathlib.Path(sys.argv[-1])/'FAULT_OWNER_PREFIX.txt'\np.write_bytes(b'owned shortchild prefix')\ntime.sleep(10)\n"
        import base64
        capsule['files']['owner.py']={**assemble.pin(stub),'base64':base64.b64encode(stub).decode()}
        fault='''\ndef injected_pidfd_open(pid):
 deadline=time.monotonic()+2
 while not (Path(FAULT_OUTPUT)/'FAULT_OWNER_PREFIX.txt').exists():
  if time.monotonic()>deadline:raise RuntimeError('short owner did not start')
  time.sleep(.01)
 raise OSError('manufactured pidfd-open ACK failure')
os.pidfd_open=injected_pidfd_open
'''
        text=(ROOT/'bootstrap.py').read_text()+"\nFAULT_OUTPUT="+repr(str(output))+fault
        text+="\nrun(json.loads("+repr(json.dumps(capsule))+"),output="+repr(str(output))+",scratch="+repr(str(scratch))+")\n"
        script=target/'MANUFACTURED_PROVIDER.py';script.write_text(text)
        p=subprocess.run([sys.executable,'-B',str(script)],capture_output=True,timeout=10)
        (target/'provider.stdout').write_bytes(p.stdout);(target/'provider.stderr').write_bytes(p.stderr)
        self.assertEqual(p.returncode,0,p.stderr.decode())
        result=json.loads((output/'BOOTSTRAP_RESULT.json').read_bytes())
        self.assertTrue(result['owner_reaped']);self.assertGreater(result['waited_owner_cpu_seconds'],0)
        self.assertTrue(result['cleanup_unknown']);self.assertFalse(result['scientific_qualified'])
        self.assertFalse(result['aggregate_cost_complete']);self.assertTrue(result['export_tree_read_permitted'])
        self.assertIn('pidfd-open ACK failure',result['supervision_errors'][0]['message'])
        self.assertEqual((output/'FAULT_OWNER_PREFIX.txt').read_bytes(),b'owned shortchild prefix')
        manifest=json.loads((output/'KAGGLE_MANIFEST.json').read_bytes())
        self.assertIn('FAULT_OWNER_PREFIX.txt',{r['path']for r in manifest['files']})
if __name__=='__main__':unittest.main(verbosity=2)
