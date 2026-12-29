"""Independent integrity readback of saved original N7 S; no inference replay."""
from pathlib import Path
from fractions import Fraction
import json,sys,math,time,traceback
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v3')
SOURCE=ROOT/'frozen_source'
OUT=ROOT/'S_INDEPENDENT_READBACK_v1'
sys.path.insert(0,str(SOURCE/'source'))
from n7_bootstrap import paths
paths()
from n7_runtime_io import manifest
from actor72_io import record
from pp_io import save,parse,read,external
from n7_artifacts import admit_actual
from n7_saved import auxiliary
from n7_contract import STAGES
from modal_recording import cost
from pe_contract import EPISODES,PARTICIPANTS,ARM_NAMES,CONTEXT_WEIGHTS
from mm4_public import save as public_save
spec=json.load(sys.stdin)
def main():
 began=time.monotonic()
 sha=spec['source_manifest_sha256'];exe=spec['executor_manifest_sha256']
 if sha!='d9c3b7c7071398c870b1cf8c90916287e7274c9b516f395dd1562194d285956c' or exe!='0bb652ac5107e0861a02fabd4489a50c4b50daba78b11c6b7e56a4a4a9ac56ed':
  raise ValueError('Exact original N7 v3 source')
 scope={'source_sha':sha,'executor_sha':exe,
  'source_files':manifest(SOURCE,'SOURCE_MANIFEST.json',sha),
  'executor_files':manifest(ROOT/'execution','EXECUTOR_MANIFEST.json',exe)}
 OUT.mkdir(mode=0o700,exist_ok=False)
 from pp_io import write
 write(OUT/'READBACK.py',spec['reader_source'].encode())
 save(OUT/'INPUT.original.json',{k:v for k,v in spec.items() if k!='reader_source'})
 normal={k:save(OUT/('S_'+k.upper()+'.original.json'),v) for k,v in spec['S_normal'].items()}
 if set(normal)!={'request','start','status','logs'}:raise ValueError('Complete actual normal originals')
 root=ROOT/STAGES['S']['output']
 binding={'root':str(root),'job_id':spec['S_job_id'],'normal_originals':normal}
 for k,p,cap in [('result',root/'science/RESULT.json',16<<20),
  ('science_receipt',root/'control/science.RECEIPT.json',16<<20),
  ('outer_receipt',root/'OUTER_RECEIPT.json',16<<20),
  ('science_archive',root/'science.original.zip',STAGES['S']['science_archive_bytes']),
  ('control_archive',root/'control.original.zip',64<<20)]:
  binding[k]={'path':str(p),**record(p,cap)}
 bp=save(OUT/'SCORING_BINDING.json',binding)
 result,proof=admit_actual(binding,stage='S',**scope)
 proofpin=save(OUT/'FULL_ADMISSION.json',proof)
 for key,which in [('generation','generation_binding'),('independent_readback','readback_binding'),('target_release','target_binding')]:
  if proof['inputs'][key]!=parse(external(spec[which],1<<20)):raise ValueError('Exact saved predecessor '+key)
 study=result['study']
 if (study['passed'] is not True or study['named_calls']!=353 or len(study['phases'])!=30
  or study['new_native_LINEARIZE']!=0 or study['actual_native_callbacks']!=0
  or study['test_DP_LP_updates_FD_VJP']!=0 or study['test_reselection']!=0
  or study['new_public_generation_calls']!=0):
  raise ValueError('Original frozen four-static-arm scoring matrix')
 expected={'targets':('pe7_targets',77,cost(decode=28)),
  'aggregate':('pe7_aggregate',24,cost())}
 for i,e in enumerate(EPISODES):
  for j,a in enumerate(ARM_NAMES):
   pid='pe7_score_%02d_%d'%(i,j)
   expected[pid]=(pid,9,cost(decode=4,visible_check=4))
 if set(study['phases'])!=set(expected):raise ValueError('Exactly all30 original scoring phases')
 phase_pins={}
 (OUT/'phase_proofs').mkdir(mode=0o700)
 for key,(pid,count,work) in expected.items():
  ref=study['phases'][key]
  p=auxiliary(ref,source_sha=sha,expected_root=root/'science/scored/phases'/pid,
   expected_named=count,expected_work=work,native_expected=0)
  path=OUT/'phase_proofs'/(pid+'.json')
  pin=public_save(path,p);phase_pins[key]={'path':str(path),**pin}
 if sum(x[1] for x in expected.values())!=353:raise ValueError('Complete phase call total')
 rows=study['objectives'];agg=study['aggregate']
 if set(rows)!=set(EPISODES) or set(agg['arms'])!=set(ARM_NAMES):raise ValueError('Exact row and arm support')
 for e in EPISODES:
  if set(rows[e])!=set(ARM_NAMES):raise ValueError('Complete fixed arms per row')
  for a in ARM_NAMES:
   v=rows[e][a];f=v['exact_net']
   exact=Fraction(int(f['numerator']),int(f['denominator']))
   if (v['mask'] is None or v['new_native_LINEARIZE']!=0 or v['critic_called'] is not False
    or v['static_has_no_continuation_C0'] is not True
    or v['recursive_ndu']!=float(exact) or v['external_ce']!=float(exact)):
    raise ValueError('Saved static net exactly agrees with the retained rational value')
 def ce(values,weights):
  words=[math.log(float(w))-4.0*float(v) for w,v in zip(weights,values)]
  m=max(words)
  return -(m+math.log(math.fsum(math.exp(x-m) for x in words)))/4.0
 checks=[]
 for a in ARM_NAMES:
  for key in ('recursive_ndu','external_ce'):
   values=[rows[e][a][key] for e in EPISODES]
   for group,indices in [('all',tuple(range(7))),('P17',tuple(range(4))),('P37',tuple(range(4,7)))]:
    weights=CONTEXT_WEIGHTS if group=='all' else (Fraction(1,len(indices)),)*len(indices)
    calculated=ce([values[i] for i in indices],weights)
    saved=agg['arms'][a][key] if group=='all' else agg['arms'][a][key+'_by_participant'][group]['value']
    error=abs(calculated-saved)
    if not math.isfinite(error) or error>1e-12:raise ValueError('Saved aggregate CE arithmetic mismatch')
    checks.append({'arm':a,'quantity':key,'group':group,'saved':saved,
     'independent_saved_number_recalculation':calculated,'absolute_error':error})
 if len(checks)!=24:raise ValueError('Exactly24 declared saved-number arithmetic checks')
 numeric=save(OUT/'NUMERIC_READBACK.json',{'passed':True,'eta':4,'tolerance':1e-12,
  'scope':'Saved F64 values only; no new target decode, quality evaluation or native/model call',
  'strict_interval_certificate':False,'checks':checks,
  'maximum_absolute_error':max(c['absolute_error'] for c in checks)})
 if (manifest(SOURCE,'SOURCE_MANIFEST.json',sha)!=scope['source_files']
  or manifest(ROOT/'execution','EXECUTOR_MANIFEST.json',exe)!=scope['executor_files']):
  raise ValueError('Source or executor changed during readback')
 summary={'schema':'ndu.n7.original-S-independent-readback.v1','passed':True,
  'scoring_binding':bp,'full_normal_and_both_archives':proofpin,
  'source_manifest_sha256':sha,'executor_manifest_sha256':exe,
  'model_freeze_identity':result['model_freeze_identity'],
  'frozen_arms':result['freeze']['value']['arms'],
  'episodes':EPISODES,'participants':PARTICIPANTS,
  'context_weights':[{'numerator':str(x.numerator),'denominator':str(x.denominator)} for x in CONTEXT_WEIGHTS],
  'objectives':rows,'aggregate':agg,'matrix':study['matrix'],
  'phase_readback_proofs':phase_pins,'phases_verified':30,'named_calls_verified':353,
  'saved_number_CE_recomputations':24,'numeric_readback':numeric,
  'maximum_numeric_absolute_error':max(c['absolute_error'] for c in checks),
  'new_model_encoder_codec_native_or_quality_calls':0,
  'new_original_private_target_source_requests':0,
  'saved_private_target_bytes_read_for_integrity_verification':True,
  'new_training_or_test_selection':0,'automatic_adoption':False,
  'descriptive_participant_count':2,'population_claim':False,
  'science_process':proof['process'],'science_receipt':proof['receipt'],
  'whole_source_and_executor_unchanged':True,
  'reader_source':{'path':str(OUT/'READBACK.py'),**record(OUT/'READBACK.py',1<<20)},
  'elapsed_seconds':time.monotonic()-began}
 pin=save(OUT/'RESULT.json',summary)
 print(json.dumps({'passed':True,'result':pin,'numeric_readback':numeric,
  'scoring_binding':bp,'phases_verified':30,'named_calls_verified':353,
  'saved_number_CE_recomputations':24,'maximum_numeric_absolute_error':summary['maximum_numeric_absolute_error'],
  'new_model_encoder_codec_native_or_quality_calls':0},sort_keys=True,separators=(',',':')))
try:main()
except BaseException as exc:
 failure={'passed':False,'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc(),
  'automatic_replay':False}
 if OUT.is_dir() and not (OUT/'FAILED.json').exists():save(OUT/'FAILED.json',failure)
 print(json.dumps(failure,sort_keys=True))
 raise
