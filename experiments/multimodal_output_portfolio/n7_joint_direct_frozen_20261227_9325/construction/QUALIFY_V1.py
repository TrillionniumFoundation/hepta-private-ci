"""Actual entry import, complete saved words and public provenance; no forward."""
from pathlib import Path
from fractions import Fraction
import sys,json,os,runpy,shutil,time,traceback
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1')
sys.path.insert(0,str(ROOT/'source'))
from new7_common import *
from mm4_environment import before,after
import modal_study,mm4_direct
spec=json.load(sys.stdin);sha=spec['source_manifest_sha256'];out=ROOT/'qualification_v1';out.mkdir(mode=0o700)
began=time.monotonic();failure=None;errors=[];env=None;result=None;state=source_state(sha)
save(out/'INPUT.json',spec);reg=registration()
try:
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});env=before(DEPENDENCY/'vendor_b2',out)
 ns=runpy.run_path(str(SOURCE/'run_new7.py'),run_name='new7_zero_forward_entry_qualification')
 if set(ns['STAGES'])!={'G','R'} or ns['ROOT']!=ROOT:raise ValueError('No hidden target-stage entry')
 import new7_generate,new7_readback,new7_artifacts
 freeze,admitted,gp,rp=context(reg)
 models=candidates(freeze,reg);owners_after(models,reg)
 for k in range(5):
  for name,total in [('joint',modal_study.expected_work((k,k))),('direct',mm4_direct.expected_work((k,k)))]:
   expected={key:value//(4 if key in ('decode','visible_check') else 2) for key,value in total.items()}
   if expected!=work(name,k):raise ValueError('Full-table original integer work contract '+name)
   if any(work('direct',k)[x]>work('joint',k)[x] for x in expected):raise ValueError('Shared allowance')
 if sum(Fraction(int(r['numerator']),int(r['denominator'])) for r in reg['cohort_weights'])!=1:
  raise ValueError('Exact registered cohort mass')
 public_files=[]
 for i,row in enumerate(reg['public_rows']):
  w=reg['cohort_weights'][i]
  if w['episode_id']!=row['episode_id'] or w['participant_id']!=row['participant_id']:
   raise ValueError('Per-observation fixed cohort mapping')
  for p in row['observed']:external(p,65536);public_files.append(p)
  for p in row['embeddings']:external(p['file'],6144);public_files.append(p['file'])
 if len(public_files)!=56 or len({p['path'] for p in public_files})!=56:raise ValueError('All56 distinct exact public files')
 if any(n=='torch' or n.startswith(('torch.','transformers','scipy')) for n in sys.modules):
  raise ValueError('No new foundation model provider')
 duplicates=[]
 for proc in Path('/proc').iterdir():
  if not proc.name.isdecimal() or int(proc.name)==os.getpid():continue
  try:args=(proc/'cmdline').read_bytes().split(b'\0')
  except (FileNotFoundError,PermissionError,ProcessLookupError):continue
  if str(SOURCE/'run_new7.py').encode() in args:duplicates.append(int(proc.name))
 if duplicates or any((ROOT[x['output']]).exists() for x in STAGES.values()):
  raise ValueError('No duplicate or prior new7 actual run')
 free=shutil.disk_usage(ROOT).free
 if free<STAGES['G']['minimum_free_bytes']:raise ValueError('Frozen common disk allowance')
 result={'schema':'ndu.new7.zero-forward-qualification.v1','passed':True,'source_manifest_sha256':sha,
  'registration_identity':digest(reg),'complete_original_N7_G_R_admitted':True,
  'full_two_candidate_NPZ_words_and_owner_identities_verified':True,
  'candidate_owners':{n:models['owners'][n].identity for n in CANDIDATES},
  'public_files_full_SHA_checked':56,'all5_integer_text_geometries_match_original_work_contract':True,
  'original_sources_before_after_unchanged':True,'actual_entry_imported':str(SOURCE/'run_new7.py'),
  'main_invoked':False,'new_model_forward_encoder_codec_score_target_calls':0,
  'saved_word_owner_restoration_is_not_forward_inference':True,
  'real_available_disk_bytes':free,'same_candidate_concurrent_jobs':duplicates,
  'T_requires_S_source_freeze_and_new_G_R':True,'T_access_permitted':False,
  'elapsed_seconds':time.monotonic()-began}
except BaseException as exc:failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
finally:
 if env is not None:
  try:after(env,out)
  except BaseException as exc:errors.append({'stage':'environment_after','error':repr(exc)})
 try:
  if source_state(sha)!=state:raise ValueError('Whole own/dependency source changed')
 except BaseException as exc:errors.append({'stage':'source_after','error':repr(exc)})
 save(out/'PROCESS.json',{'passed':failure is None and not errors,'error':failure,'finalization_errors':errors,
  'new_forward_codec_target_calls':0})
 if failure is None and not errors:
  p=save(out/'RESULT.json',result)
  print(json.dumps({'passed':True,'result':{'path':str(out/'RESULT.json'),**p},'new_forward_codec_target_calls':0},sort_keys=True,separators=(',',':')))
 else:print(json.dumps({'passed':False,'error':failure,'finalization_errors':errors},sort_keys=True,separators=(',',':')))
if failure is not None or errors:raise SystemExit(1)
