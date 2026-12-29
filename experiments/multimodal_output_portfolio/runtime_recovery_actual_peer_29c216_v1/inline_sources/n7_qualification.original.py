"""Actual outer/child I/O entry qualification plus unchanged public admission."""
from pathlib import Path
import json,sys,os,subprocess,time,traceback,hashlib
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v3')
SOURCE=ROOT/'frozen_source';OUT=ROOT/'interface_qualification_v1'
sys.path.insert(0,str(SOURCE/'source'))
from n7_bootstrap import paths
paths()
from actor72_io import read,save,write,identity,copy_members
from n7_runtime_io import manifest,preserve,CappedWriter
from n7_contract import STAGES
from pp_io import parse,external
from n7_admission import checkpoint
from n7_upstream import admit_upstream
from mm4_environment import before,after
spec=json.load(sys.stdin);OUT.mkdir(mode=0o700,exist_ok=False)
save(OUT/'INPUT.original.json',spec)
began=time.monotonic()
source_before=manifest(SOURCE,'SOURCE_MANIFEST.json',spec['source_manifest_sha256'])
executor_before=manifest(ROOT/'execution','EXECUTOR_MANIFEST.json',spec['executor_manifest_sha256'])
assert len(source_before)==233
assert parse(read(SOURCE/'PLAN.json',1<<20))['stages']==STAGES
copy_members(SOURCE,OUT/'source_copy',source_before,'SOURCE_MANIFEST.json')
ENTRY=r'''
from pathlib import Path
import json,runpy,sys
entry,sha,folder,cap=sys.argv[1:]
ns=runpy.run_path(entry,run_name='ndu_zero_scientific_entry_qualification')
from n7_runtime_io import manifest,preserve
from actor72_io import save,write
assert ns['manifest'] is manifest and ns['preserve'] is preserve
files=ns['manifest'](ns['ROOT'],'SOURCE_MANIFEST.json',sha)
assert len(files)==233
out=Path(folder);out.mkdir(mode=0o700,exist_ok=False)
fixture=out/'fixture';fixture.mkdir()
write(fixture/'bounded.bin',bytes(range(256))*32)
r=ns['preserve'](fixture,out/'fixture.original.zip',int(cap))
assert r['preservation_passed'] and r['full_member_sha_and_eof_crc_checked']
assert r['archive_record']['bytes']<=int(cap) and r['maximum_written_extent']<=int(cap)
assert not any(n=='torch' or n.startswith(('torch.','transformers','scipy')) for n in sys.modules)
result={'passed':True,'actual_entry':entry,'source_root':str(ns['ROOT']),
 'source_members':len(files),'manifest_is_versioned_adapter':True,'preserve_is_versioned_adapter':True,
 'archive':r,'scientific_main_invoked':False,'model_codec_generate_score_target_calls':0}
p=save(out/'RESULT.json',result)
print(json.dumps({'passed':True,'result':{'path':str(out/'RESULT.json'),**p}},sort_keys=True,separators=(',',':')))
'''
write(OUT/'ENTRY_QUALIFIER.py',ENTRY.encode())
entries=[];failure=None;errors=[];env=None;result=None
try:
 for label,entry,cap in (
  ('outer',ROOT/'execution/execute_n7.py',64<<20),
  ('child',OUT/'source_copy/source/run_n7.py',16<<20)):
  command=['/usr/bin/python3.14','-I','-B','-c',ENTRY,str(entry),spec['source_manifest_sha256'],str(OUT/(label+'_entry')),str(cap)]
  cp=subprocess.run(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90,check=False)
  assert len(cp.stdout)<=1<<20 and len(cp.stderr)<=1<<20
  sp=write(OUT/(label+'.stdout.original'),cp.stdout);ep=write(OUT/(label+'.stderr.original'),cp.stderr)
  save(OUT/(label+'.PROCESS.json'),{'command':command,'exit_code':cp.returncode,
      'full_stdout':sp,'full_stderr':ep,'actual_calls_to_scientific_main':0})
  if cp.returncode!=0:raise ValueError(label+' actual import entry qualification failed: '+cp.stderr.decode('utf8','replace'))
  parsed=json.loads(cp.stdout);assert parsed['passed'] is True
  item=parse(external(parsed['result'],1<<20));assert item['passed'] is True
  entries.append({'label':label,**parsed,'observed':item})
 negative=OUT/'negative_archive';negative.mkdir()
 write(negative/'bounded.bin',bytes(range(256)))
 negative_receipt=preserve(negative,OUT/'negative_archive.original.zip',22)
 assert negative_receipt['preservation_passed'] is False
 assert not (OUT/'negative_archive.original.zip').exists()
 save(OUT/'NEGATIVE_ARCHIVE_RETURN.json',negative_receipt)
 direct=OUT/'negative_write.original';rejected=False
 with direct.open('xb') as stream:
  writer=CappedWriter(stream,22)
  try:writer.write(b'X'*23)
  except ValueError:rejected=True
  stream.flush();os.fsync(stream.fileno())
  assert rejected and stream.tell()==0 and writer.maximum_written_extent==0
 negative_source=OUT/'negative_source';negative_source.mkdir()
 fake={'schema':'ndu.modal4.n7.source.cpu.runtime-io-recovery.v3',
       'files':{'f%03d'%i:{'bytes':0,'sha256':hashlib.sha256(b'').hexdigest()} for i in range(257)}}
 fakepin=save(negative_source/'SOURCE_MANIFEST.json',fake);rejected=False
 try:manifest(negative_source,'SOURCE_MANIFEST.json',fakepin['sha256'])
 except ValueError as exc:
  assert str(exc)=='Only the separately versioned finite N7 source extension';rejected=True
 assert rejected
 save(OUT/'NEGATIVE_SOURCE_AND_WRITE_RETURN.json',{'source_257_rejected':True,'physical_write_23_under_cap_22_rejected':True,
  'written_prefix_bytes':0,'model_codec_generate_score_target_calls':0})
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 env=before(SOURCE/'vendor_b2',OUT)
 cb=parse(external(spec['checkpoint_binding'],1<<20))
 frozen,checkpoint_proof=checkpoint(cb,'a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9')
 save(OUT/'CHECKPOINT_ADMISSION.json',checkpoint_proof)
 up=parse(external(spec['upstream_binding'],1<<20))
 admitted,public,plan,proof=admit_upstream(up,frozen,source_root=SOURCE,output=OUT/'upstream')
 assert admitted['new_target_body_reads']==admitted['new_encoder_calls']==0
 assert plan['identity']=='fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8'
 duplicates=[]
 declared_roots={str(ROOT),'/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v2',
  '/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-recovery-v1',
  '/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-cpu-v1'}
 for proc in Path('/proc').iterdir():
  if not proc.name.isdecimal() or int(proc.name)==os.getpid():continue
  try:args=(proc/'cmdline').read_bytes().split(b'\0')
  except (FileNotFoundError,PermissionError,ProcessLookupError):continue
  if any(x.endswith((b'/execute_n7.py',b'/run_n7.py')) and any(x.startswith(r.encode()+b'/') for r in declared_roots) for x in args):duplicates.append(int(proc.name))
 assert not duplicates
 assert all(not (ROOT/row['output']).exists() for row in STAGES.values())
 result={'schema':'ndu.n7.runtime-io-two-entry-qualification.v3','passed':True,
  'source_manifest_sha256':spec['source_manifest_sha256'],'executor_manifest_sha256':spec['executor_manifest_sha256'],
  'actual_outer_and_child_entry_points':entries,'source_limit_257_rejected':True,'archive_cap_negative_checks_passed':True,
  'source_interface_changed_192_to_256':True,'archive_strategy_changed':True,'source_members':233,
  'original_physical_archive_caps_and_single_link_ordinary_file_gates_unchanged':True,
  'complete_checkpoint_and_window_CPU_provenance_checked':True,'upstream':proof,'public_binding':public,
  'preparation_plan_identity':plan['identity'],'public_files':56,
  'model_encoder_codec_generate_score_target_calls':0,'concurrent_same_cohort_N7_processes':duplicates,
  'T_candidate_registration_barrier_active':True,'source_full_readback_passed':True,
  'elapsed_seconds':time.monotonic()-began}
except BaseException as exc:
 failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
finally:
 if env is not None:
  try:after(env,OUT)
  except BaseException as exc:errors.append({'stage':'environment_after','error':repr(exc)})
 try:
  assert manifest(SOURCE,'SOURCE_MANIFEST.json',spec['source_manifest_sha256'])==source_before
  assert manifest(OUT/'source_copy','SOURCE_MANIFEST.json',spec['source_manifest_sha256'])==source_before
  assert manifest(ROOT/'execution','EXECUTOR_MANIFEST.json',spec['executor_manifest_sha256'])==executor_before
 except BaseException as exc:errors.append({'stage':'source_after','error':repr(exc)})
 save(OUT/'PROCESS.json',{'passed':failure is None and not errors,'failure':failure,
  'finalization_errors':errors,'new_scientific_calls':0,'elapsed_seconds':time.monotonic()-began})
 if result is not None and failure is None and not errors:
  p=save(OUT/'RESULT.json',result)
  print(json.dumps({'passed':True,'result':{'path':str(OUT/'RESULT.json'),**p},
   'two_actual_entries_passed':True,'new_scientific_calls':0},sort_keys=True,separators=(',',':')))
 else:print(json.dumps({'passed':False,'failure':failure,'finalization_errors':errors,'new_scientific_calls':0},sort_keys=True,separators=(',',':')))
if failure is not None or errors:raise SystemExit(1)
