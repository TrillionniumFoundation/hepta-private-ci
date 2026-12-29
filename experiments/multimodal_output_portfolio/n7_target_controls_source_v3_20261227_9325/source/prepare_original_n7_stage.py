"""Create controls for original N7 T or S; no scientific evaluation here."""
from pathlib import Path
import argparse,json,sys
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v3')
SOURCE=ROOT/'frozen_source'
sys.path.insert(0,str(SOURCE/'source'))
from n7_bootstrap import paths
paths()
from n7_runtime_io import manifest
from actor72_io import record
from pp_io import save,parse,read,external,normal,tool
from n7_contract import STAGES
from n7_admission import checkpoint,generation,readback,target_install
ap=argparse.ArgumentParser();ap.add_argument('--stage',choices=('T','S'),required=True);args=ap.parse_args()
spec=json.load(sys.stdin);stage=args.stage
sha=spec['source_manifest_sha256'];exe=spec['executor_manifest_sha256']
if sha!='d9c3b7c7071398c870b1cf8c90916287e7274c9b516f395dd1562194d285956c' or exe!='0bb652ac5107e0861a02fabd4489a50c4b50daba78b11c6b7e56a4a4a9ac56ed':
 raise ValueError('Unchanged original N7 v3 source')
scope={'source_sha':sha,'executor_sha':exe,
 'source_files':manifest(SOURCE,'SOURCE_MANIFEST.json',sha),
 'executor_files':manifest(ROOT/'execution','EXECUTOR_MANIFEST.json',exe)}
if (ROOT/STAGES[stage]['output']).exists():raise ValueError('No repeated or overwritten original stage')
out=ROOT/('stage_controls_'+stage+'_v1');out.mkdir(mode=0o700,exist_ok=False)
cp=parse(external(spec['checkpoint_binding'],1<<20));freeze,_=checkpoint(cp,'a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9')
g=parse(external(spec['generation_binding'],1<<20));r=parse(external(spec['readback_binding'],1<<20))
gen,public,gp,_=generation(g,freeze,**scope);_,rp,_=readback(r,freeze,g,gen,gp,**scope)
binding={'schema':'ndu.modal4.n7.input.v2','stage':stage,'source_manifest_sha256':sha,
 'executor_manifest_sha256':exe,'checkpoint_export':cp,'model_freeze_identity':freeze['identity'],
 'generation':g,'independent_readback':r}
evidence={}
if stage=='T':
 op=Path('/home/qian-qi/work/ndu-n7-target-operator-93254713-v1')
 opfiles=manifest(op/'source','SOURCE_MANIFEST.json',spec['operator_source_sha256'])
 originals={k:save(out/'OPERATOR_NORMAL'/('NORMAL_'+k.upper()+'.json'),v)
            for k,v in spec['operator_normal'].items()}
 proof=normal(originals,expected_job=spec['operator_job_id'],expected_key='ndu-original-n7-target-transport-assembly-93254713-v1')
 req=proof['request']
 if (req['host']!='rog' or req['executable']!='/usr/bin/python3.14' or
     req['args']!=['-I','-B',str(op/'source/target_operator.py'),'--mode','assemble','--source-sha',spec['operator_source_sha256']]):
  raise ValueError('Actual completed exact target-byte assembler')
 if spec['operator_result']['path']!=str(op/'first_assembly_v1/RESULT.json'):
  raise ValueError('Fixed original completed packet result')
 printed=parse(tool(external(originals['logs'],1<<20))['stdout']['text'].encode())
 if (printed['passed'] is not True or printed['mode']!='assemble' or printed['error'] is not None
     or printed['finalization_errors'] or printed['result']!=spec['operator_result']):
  raise ValueError('Actual normal returned precisely this packet result pin')
 result=parse(external(spec['operator_result'],1<<20))
 if (result['passed'] is not True or result['schema']!='ndu.n7.actual-operator-target-packet.v1'
     or result['operator_source_manifest_sha256']!=spec['operator_source_sha256']
     or result['source_calls']!=35 or result['descriptors']!=7 or result['payloads']!=28
     or result['target_decode_score_encoder_model_calls']!=0 or result['whole_return_files']!=35):
  raise ValueError('All35 actual original target sources and complete retained returns')
 process=parse(read(op/'first_assembly_v1/PROCESS.json',1<<20))
 if process['passed'] is not True or process['error'] is not None or process['finalization_errors']:
  raise ValueError('Actual whole operator process')
 after=parse(read(op/'first_assembly_v1/SOURCE_AFTER.json',1<<20))
 if after!={'unchanged':True,'files':opfiles,'source_manifest_sha256':spec['operator_source_sha256']}:
  raise ValueError('Whole operator source unchanged')
 binding.update(operator_packet=result['packet'],operator_history=result['history'])
 evidence={'actual_target_operator_result':spec['operator_result'],
  'actual_operator_normal':{'job_id':proof['job_id'],'originals':proof['originals'],
   'normal_originals':originals,'full_original_request_retained_privately':True,
   'stdin_contains_private_original_source_returns':True},
  'new_candidate_actual_G_R_and_S_review_gate':result['gate_result'],
  'new_candidate_registration_and_target_free_output_barrier_passed':True}
else:
 normals={k:save(out/'T_NORMAL'/('NORMAL_'+k.upper()+'.json'),v) for k,v in spec['T_normal'].items()}
 t=ROOT/STAGES['T']['output'];tb={'root':str(t),'job_id':spec['T_job_id'],'normal_originals':normals}
 for k,p,cap in [('result',t/'science/RESULT.json',16<<20),('science_receipt',t/'control/science.RECEIPT.json',16<<20),
  ('outer_receipt',t/'OUTER_RECEIPT.json',16<<20),('science_archive',t/'science.original.zip',STAGES['T']['science_archive_bytes']),
  ('control_archive',t/'control.original.zip',64<<20)]:
  tb[k]={'path':str(p),**record(p,cap)}
 tp=save(out/'TARGET_RELEASE_BINDING.json',tb)
 release,release_proof,_=target_install(tb,freeze,g,r,rp,public,**scope)
 save(out/'TARGET_RELEASE_ADMISSION.json',release_proof)
 binding['target_release']=tb;evidence={'actual_T_binding':tp,'scientific_target_release_not_yet_called_in_this_stage':True}
bp=save(out/'INPUT_BINDING.json',binding);commit='sha256:'+sha
publication={'schema':'ndu.modal4.n7.publication.v2','stage':stage,'commit':commit,
 'source_publication_kind':'immutable_runtime_source_package','preexecution_GitHub_commit':None,
 'source_manifest_sha256':sha,'executor_manifest_sha256':exe,'authorize_once':STAGES[stage]['normal_key'],
 'automatic_followup':False,'source_full_readback_passed':True,'actual_checkpoint_export_verified':True,
 'actual_G_and_independent_R_verified':True,'new_compile_runs':0,
 'original_four_arms_numerical_source_cost_and_selection_unchanged':True,
 'source_manifest_acceptance_and_archive_runtime_interfaces_changed':True,
 'explicit_runtime_IO_profile':'ndu.n7.runtime-io-recovery.v3',**evidence}
pp=save(out/'PUBLICATION.json',publication)
request={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-B',str(ROOT/'execution/execute_n7.py'),
 '--stage',stage,'--output',str(ROOT/STAGES[stage]['output']),'--source-manifest',sha,'--executor-manifest',exe,
 '--published-commit',commit,'--publication',pp['path'],'--publication-sha256',pp['sha256'],
 '--input-binding',bp['path'],'--input-binding-sha256',bp['sha256']],
 'cwd':str(ROOT),'idempotency_key':STAGES[stage]['normal_key'],'timeout_seconds':STAGES[stage]['normal_seconds'],
 'cpu_quota_percent':100,'memory_max_bytes':4<<30,'nice':15,
 'env':{'OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'}}
qp=save(out/'NORMAL_REQUEST.json',request)
if (manifest(SOURCE,'SOURCE_MANIFEST.json',sha)!=scope['source_files']
    or manifest(ROOT/'execution','EXECUTOR_MANIFEST.json',exe)!=scope['executor_files']):
 raise ValueError('Whole original source and executor unchanged')
print(json.dumps({'passed':True,'stage':stage,'publication':pp,'binding':bp,'request':qp,
 'request_value':request,'new_model_encoder_codec_native_score_calls':0,**evidence},
 sort_keys=True,separators=(',',':')))
