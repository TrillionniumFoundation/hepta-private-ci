"""Freeze exact reviewed sources and stage a new owner; no candidate import."""
import ast
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = Path('/home/agent/ndu-joint-moments-fixed8-282018-r395-v1')
EXPECTED = {
 'joint_moment_state.py': (11423,'1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db'),
 'qualify_joint_moments.py': (15224,'1c45f1fc5f131a4402fceaa9fd7cd7d43c8c2642aa233d6a287b16601cd8a1e0'),
 'RUN_OWNER.py': (13316,'87fc9d50e4cd00981d3c3e41c1bfc97893553b389339ae4df977c1ec8a2299fd'),
 'RUN_ONCE.py': (9148,'2ac12c51f5945517c0d90d2caee56679738daf588392df8e6362b22a4c123777'),
 'FIXED8_SPEC.md': (3108,'fa5744771113ebe67c79b3eef04655d4ff6b1a87a3515112cb9bbf7e7cb346c5'),
}
def pin(raw):
 return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def encoded(value):
 return (json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()
def save(path,raw):
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  view=memoryview(raw)
  while view:
   n=os.write(fd,view)
   if not 0<n<=len(view):raise OSError('short write')
   view=view[n:]
  os.fsync(fd)
 finally:os.close(fd)
 assert path.read_bytes()==raw
buffers={}
for name,wanted in EXPECTED.items():
 raw=(ROOT/name).read_bytes()
 assert (len(raw),hashlib.sha256(raw).hexdigest())==wanted
 if name.endswith('.py'):ast.parse(raw,filename=name)
 target_name='source/'+name if name in ('joint_moment_state.py','qualify_joint_moments.py') else name
 buffers[target_name]=raw
interpreter=Path('/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12')
assert interpreter.resolve()==interpreter
ipin=pin(interpreter.read_bytes())
assert ipin==dict(bytes=13363368,sha256='ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796')
assert not TARGET.exists() and not TARGET.is_symlink()
fs=os.statvfs(TARGET.parent);free=fs.f_bavail*fs.f_frsize
assert free>=256<<20
freeze=dict(schema='hepta.joint-moments.fixed8.run-freeze.v1',
 status='SOURCE_FROZEN_NOT_DISPATCHED',operation_key='ndu-joint-moments-fixed8-282018-r395-local-v1',
 execution_root=str(TARGET),interpreter=dict(path=str(interpreter),pin=ipin,expected_version='3.12.16'),
 argv_flags=['-I','-S','-B'],files={n:pin(b) for n,b in buffers.items()},source_modules=2,
 entry='qualify_joint_moments.qualify(fresh_caller_journal)',entry_calls_allowed=1,
 expected_counts=dict(laws=8,candidate_entered=53,candidate_returned=38,expected_refusals=15,
 direct_references=27,exact_risk_references=7,error_bounds=3,direct_error_comparisons=10,profiles=3,
 paper_predicted_accepted_arithmetic=1084,model_provider_HIA_Hservice_old_qualification=0),
 limits=dict(CPU_soft=10,CPU_hard=15,AS=256<<20,NOFILE=64,CORE=0,FSIZE=64<<20,
 alarm=30,parent_wait=45,cleanup_wait=5,free_disk_floor=256<<20,nice_minimum=15,
 one_eligible_CPU=True,complete_RESULT_cap=2<<20),
 original_static_peer_blob='cab4be309a1006bc1e078e85e6da6b3fbde86704',
 explicit_retention_revision='761444259ddd1f4b34592c7f9311b2162a2151fc',
 actual_execution_performed=False,standard_library_closure_pinned=False,
 scope='New finite joint moments, direct atom references and conditional calibration only.',
 supervision_scope='One child; complete result cap2MiB, stream cap64MiB,45+5 parent; no hard realtime claim.')
raw=encoded(freeze);save(ROOT/'RUN_FREEZE.json',raw)
request=dict(argv=[str(interpreter),'-I','-S','-B',str(TARGET/'RUN_ONCE.py'),pin(raw)['sha256']],
 cwd=str(TARGET),operation_key=freeze['operation_key'],launch_attempted=False,candidate_calls=0)
save(ROOT/'LOCAL_REQUEST.json',encoded(request))
os.mkdir(TARGET,0o700);os.mkdir(TARGET/'source',0o700)
for name,b in buffers.items():save(TARGET/name,b)
save(TARGET/'RUN_FREEZE.json',raw)
for p in (TARGET/'source',TARGET,TARGET.parent):
 fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:os.fsync(fd)
 finally:os.close(fd)
stage=dict(status='STAGED_NOT_DISPATCHED',execution_root=str(TARGET),freeze=pin(raw),
 operation_key=freeze['operation_key'],source_files=freeze['files'],free_before_bytes=free,
 candidate_imports=0,candidate_calls=0,reference_calls=0,owner_calls=0,launcher_calls=0)
save(ROOT/'STAGE_RESULT.json',encoded(stage))
print(json.dumps(stage,sort_keys=True))

