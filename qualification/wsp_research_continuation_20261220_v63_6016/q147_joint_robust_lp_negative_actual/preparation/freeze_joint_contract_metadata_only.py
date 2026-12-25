"""Metadata/bytes only: freeze new joint LP request. No target imports/calls."""
from pathlib import Path
import ast,copy,difflib,hashlib,json,os,shlex,stat,zipfile
OLD=Path('/workspace/scratch/601614ff46a5/neuron_q147_lp_preparation_v2')
B=Path('/workspace/scratch/601614ff46a5/neuron_q147_joint_robust_lp_preparation_v1')
M=Path('/workspace/scratch/601614ff46a5/neuron_q147_joint_robust_lp_source_v1')
C=Path('/tmp/wsp601614-q147-lp-v2-closeout-20261221')
R2=Path('/tmp/wsp601614-six-root-Q147-single-lp-execution-20261221-v2')
KEY='wsp601614-six-root-Q147-joint-robust-lp-20261221-v1'
ROOT=Path('/tmp/wsp601614-six-root-Q147-joint-robust-lp-execution-20261221-v1')
CLAIM=Path('/tmp/wsp601614-six-root-Q147-joint-robust-lp-20261221-v1.claim.json')
def pin(p):
 p=Path(p);b=p.read_bytes()
 return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(name,obj):
 p=B/name
 with p.open('x') as f:f.write(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
 return pin(p)
def literal(source,name):
 for node in ast.parse(source).body:
  if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in node.targets):
   return ast.literal_eval(node.value)
 raise ValueError('missing literal '+name)
oldp=json.loads((OLD/'PROTOCOL_FROZEN.json').read_bytes())
olde=json.loads((OLD/'LOCAL_ENVELOPE_FROZEN.json').read_bytes())
assert not ROOT.exists() and not CLAIM.exists()
limits=literal((B/'run_lp.py').read_text(),'LIMITS')
assert limits['child_CPU_soft']==45 and limits['child_CPU_hard']==46
assert limits['child_wall_seconds']==60 and limits['AS_bytes']==1073741824
sources=copy.deepcopy(oldp['sources'])
sources['joint_robust_rows']=pin(M/'source/joint_robust_rows.py')
sources['joint_single_lp']=pin(M/'source/joint_single_lp.py')
assert sources['joint_robust_rows']['sha256']=='88cfe8721c7b75c6b69ea263e579304ff174f8370925dcb4f52e0d42833b3856'
assert sources['joint_single_lp']['sha256']=='ccdd6975e58f10d140735e0fbc82fae526087947c2aff64e32f7bf381a7c8fe7'
for item in sources.values():assert pin(item['path'])==item
profile=json.loads((OLD/'RUNTIME_PROFILE_FROZEN.json').read_bytes())
old_profile=copy.deepcopy(profile)
profile['task_source_paths']=sorted(x['path'] for x in sources.values())
profile_pin=put('RUNTIME_PROFILE_FROZEN.json',profile)
runtime_pin=oldp['runtime_inventory'];assert pin(runtime_pin['path'])==runtime_pin
inventory=json.loads(Path(runtime_pin['path']).read_bytes())
assert inventory['file_count']==4141 and len(inventory['files'])==4141
metadata_bad=[]
for item in inventory['files']:
 try:
  s=Path(item['path']).stat()
  actual=(s.st_size,s.st_uid,s.st_gid,stat.S_IMODE(s.st_mode))
  if actual!=(item['bytes'],item['uid'],item['gid'],item['mode']):
   metadata_bad.append({'path':item['path'],'actual':actual,'expected':[item[k] for k in ['bytes','uid','gid','mode']]})
 except OSError as exc:metadata_bad.append({'path':item['path'],'error':str(exc)})
assert not metadata_bad,metadata_bad[:10]
prior={
 'new_problem_not_automatic_retry':True,
 'old_V1_and_V2_not_replayed':True,
 'V1':{'scientific_key':'wsp601614-six-root-Q147-single-lp-20261221-v1',
       'observed_children':1,'model_binding':0,'solver_calls':0,'candidate_checkpoints':0,
       'status':'runtime_before_model_inputs_failed_charset_normalizer',
       'archive_library':'libfile_fde3_f-66e1dadc557081919cb5765480e67cb1_8da960a3c0b48191a74898256d846263'},
 'explicit_import_diagnostic':oldp['dependency_qualification']['one_authorized_import_diagnostic'],
 'V2':{'scientific_key':'wsp601614-six-root-Q147-single-lp-20261221-v2',
       'observed_children':1,'solver_calls':1,'candidate_checkpoints':1,
       'new_comparison_failures':8,'old46686_failures':[262,255],
       'scientific_completed':False,'closing_audit_maps_failure_not_rewritten':True,
       'process':pin(R2/'PROCESS_RECEIPT.json'),'result':pin(R2/'work/scientific/RESULT.json'),
       'archive_library':'libfile_fde3_f-28239a0232488191abd701f3194a6a7e_8da960a3c0b48191a74898256d846263',
       'archive_bytes':18502309,'archive_sha256':'a2f39b3e375e4a52c4b7d6a8a4aebda8d00768df968e968581fb83e4269be130',
       'byte_review':pin(C/'COMPLETE_BYTE_REVIEW.json'),
       'eight_failed_rows':pin(C/'SAVED_RESULT_AND_EIGHT_FAILED_ROWS.json'),
       'library_verified':pin(C/'ACTUAL_LIBRARY_VERIFIED.json')},
 'new_request_maximum_additional_solver_calls':1,
 'new_request_maximum_additional_candidate_checkpoints':1,
 'prior_costs_preserved_not_reset':True}
prior_pin=put('PRIOR_ATTEMPTS_AND_NEW_PROBLEM.json',prior)
proto=copy.deepcopy(oldp)
proto['schema']='six-root-Q147-joint-robust-lp-protocol-v1'
proto['key']=KEY;proto['scientific_output']=str(ROOT/'work/scientific')
proto['worker']=pin(B/'run_lp.py');proto['limits']=limits;proto['sources']=sources
proto['runtime_profile']=profile_pin
proto['mathematical_method']=pin(M/'METHOD_SOURCE_ONLY_ZH.md')
proto['execution_integration_addendum']=pin(B/'EXECUTION_INTEGRATION_ADDENDUM_ZH.md')
proto['prior_attempts_and_new_problem']=prior_pin
proto['historical_dependency_qualification_before_V2']=proto.pop('dependency_qualification')
proto['joint_source_bindings']=pin(M/'SOURCE_AND_INPUT_BINDINGS.json')
proto['initial_source_only_proposal']=pin(M/'PROPOSAL_SOURCE_ONLY.json')
proto['output_capacity_plan']=pin(B/'OUTPUT_CAPACITY_PLAN.json')
proto['output_limits'].update(joint_reserve_row_bytes_max=2048,coordinate_radius_row_bytes_max=1024)
proto['solver'].pop('old46686_in_solver')
proto['solver'].update(old_original_active_rows_in_solver=13165,new_comparison_rows_in_solver=5086,
  total_rows=18251,rounding_reserve_added=True,
  inequality='-Aq + new_strict*tau <= -ceil_F64(original_rhs+sum(abs(a_j)*r_j))',
  original_old_margins_unchanged=True,old_rhs_source='original_active_rhs not historical rounded rhs',
  tau_only_new_strict=True,RN32_cushion_is_not_value_gain=True,
  tolerance_or_status_proves_exact_continuous_feasibility=False,
  exact_stored_old_and_new_posteriors_always_required=True)
proto['cost_accounting'].update(joint_coordinate_cushions=147,joint_dense_words_scanned=1935255,
 joint_old_reserve_products_max=1290170,joint_new_reserve_products=219912,
 joint_guarded_rhs_additions=18251,joint_rhs_F64_seeds=18251,
 joint_rhs_upward_correction_max=18251,joint_rhs_nextafter_max=36502,
 joint_rhs_exact_lifts=54753,joint_LP_matrix_cells=2701148,
 joint_LP_matrix_bytes=21609184,joint_LP_rows=18251)
proto['resources_and_failure'].update(current_PID_maps_caller_only_exact_binding=True,
 original_runtime_source_unchanged=True,
 previous_maps_denial_retained=True)
proto_pin=put('PROTOCOL_FROZEN.json',proto)
# Full prior 33-file closure remains available; new files add to it, never omit gates.
replacements={
 str(OLD/'run_lp.py'):B/'run_lp.py',str(OLD/'run_once.py'):B/'run_once.py',
 str(OLD/'PROTOCOL_FROZEN.json'):B/'PROTOCOL_FROZEN.json',
 str(OLD/'RUNTIME_PROFILE_FROZEN.json'):B/'RUNTIME_PROFILE_FROZEN.json',
 str(OLD/'METHOD_SOURCE_ONLY_ZH.md'):M/'METHOD_SOURCE_ONLY_ZH.md'}
files=[]
for old_item in olde['files']:
 p=replacements.get(old_item['path'],Path(old_item['path']))
 files.append({'name':old_item['name'],**pin(p)})
extras=[
 ('source/joint_robust_rows.py',M/'source/joint_robust_rows.py'),
 ('source/joint_single_lp.py',M/'source/joint_single_lp.py'),
 ('preparation/EXECUTION_INTEGRATION_ADDENDUM_ZH.md',B/'EXECUTION_INTEGRATION_ADDENDUM_ZH.md'),
 ('preparation/OUTPUT_CAPACITY_PLAN.json',B/'OUTPUT_CAPACITY_PLAN.json'),
 ('preparation/PRIOR_ATTEMPTS_AND_NEW_PROBLEM.json',B/'PRIOR_ATTEMPTS_AND_NEW_PROBLEM.json'),
 ('design/SOURCE_AND_INPUT_BINDINGS.json',M/'SOURCE_AND_INPUT_BINDINGS.json'),
 ('design/PROPOSAL_SOURCE_ONLY.json',M/'PROPOSAL_SOURCE_ONLY.json'),
 ('provenance/V2_PROCESS_RECEIPT.json',R2/'PROCESS_RECEIPT.json'),
 ('provenance/V2_RESULT.json',R2/'work/scientific/RESULT.json'),
 ('provenance/V2_COMPLETE_BYTE_REVIEW.json',C/'COMPLETE_BYTE_REVIEW.json'),
 ('provenance/V2_EIGHT_FAILED_ROWS.json',C/'SAVED_RESULT_AND_EIGHT_FAILED_ROWS.json'),
 ('provenance/V2_LIBRARY_VERIFIED.json',C/'ACTUAL_LIBRARY_VERIFIED.json')]
for name,p in extras:files.append({'name':name,**pin(p)})
assert len(files)==45 and len({x['name'] for x in files})==45
assert all(x['bytes']<=4194304 for x in files)
env=copy.deepcopy(olde)
env.update(schema='six-root-Q147-joint-robust-lp-local-envelope-v1',scientific_key=KEY,
 execution_root=str(ROOT),claim_path=str(CLAIM),scientific_output=str(ROOT/'work/scientific'),
 worker=proto['worker'],runner=pin(B/'run_once.py'),protocol=proto_pin,
 files=files,file_count=len(files),frozen_file_bytes=sum(x['bytes'] for x in files),
 new_mathematical_problem_preserves_prior_negative_results=True)
env['child_argv']=[env['interpreter']['path'],'-I','-S','-B','-u',str(B/'run_lp.py'),
 str(B/'PROTOCOL_FROZEN.json'),proto_pin['sha256'],str(ROOT/'work/scientific')]
env_pin=put('LOCAL_ENVELOPE_FROZEN.json',env)
put('PARENT_LIMITS_FROZEN.json',env['limits'])
cmd=[env['interpreter']['path'],'-I','-S','-B',str(B/'run_once.py'),
 str(B/'LOCAL_ENVELOPE_FROZEN.json'),env_pin['sha256']]
request={'cmd':' '.join(shlex.quote(x) for x in cmd),'workdir':'/','shell':'/bin/bash',
         'login':False,'yield_time_ms':1000,'max_output_tokens':3000}
req_pin=put('UNIQUE_REQUEST.json',request)
disk=os.statvfs(ROOT.parent);free=disk.f_bavail*disk.f_frsize
observation={'source_only':True,'claim_exists':CLAIM.exists(),'execution_root_exists':ROOT.exists(),
 'output_volume_free_bytes':free,'minimum_free_bytes':env['limits']['minimum_free_bytes'],
 'runtime_metadata_files_checked':4141,'runtime_metadata_mismatches':metadata_bad,
 'full_runtime_bytes_rehashed_this_metadata_freezer':False,
 'runtime_full_byte_preflight_required_before_root_dispatch':True,
 'target_imports':0,'solver_calls':0,'candidates':0,'matrices_materialized':0}
assert free>=env['limits']['minimum_free_bytes']
obs_pin=put('SOURCE_ONLY_FINAL_OBSERVATION.json',observation)
# Exact structured delta is derived without target code imports.
def differences(a,b,path=''):
 out=[]
 if type(a)!=type(b):return [{'path':path,'old':a,'new':b}]
 if isinstance(a,dict):
  for k in sorted(set(a)|set(b)):
   if k not in a:out.append({'path':path+'/'+k,'old_absent':True,'new':b[k]})
   elif k not in b:out.append({'path':path+'/'+k,'old':a[k],'new_absent':True})
   else:out+=differences(a[k],b[k],path+'/'+k)
 elif a!=b:out.append({'path':path,'old':a,'new':b})
 return out
dp=put('PROTOCOL_FROM_V2_JSON_DELTA.json',differences(oldp,proto))
de=put('ENVELOPE_FROM_V2_JSON_DELTA.json',differences(olde,env))
dr=put('RUNTIME_PROFILE_TASK_PATH_ONLY_DELTA.json',differences(old_profile,profile))
assert len(json.loads(Path(dr['path']).read_bytes()))==1
ready={'schema':'joint-Q147-minimal-executable-preparation-v1','status':'FROZEN_NOT_DISPATCHED',
 'key':KEY,'unique_request':req_pin,'protocol':proto_pin,'envelope':env_pin,
 'worker':proto['worker'],'parent':env['runner'],'new_math_modules':[sources[k] for k in ('joint_robust_rows','joint_single_lp')],
 'unchanged_original_helpers':13,'full_closure_files':len(files),'full_closure_bytes':env['frozen_file_bytes'],
 'input_packets':proto['inputs'],'runtime_inventory':runtime_pin,'runtime_profile':profile_pin,
 'runtime_image_files':4141,'runtime_image_bytes':276764065,
 'method':proto['mathematical_method'],'addendum':proto['execution_integration_addendum'],
 'output_capacity_plan':proto['output_capacity_plan'],'prior_attempts':prior_pin,
 'source_diffs':[pin(B/'WORKER_FROM_V2.diff'),pin(B/'PARENT_IDENTITY_ONLY.diff')],
 'JSON_deltas':[dp,de,dr],'source_only_observation':obs_pin,'root_dispatch_only':True,
 'scientific_calls_in_preparation':0,'scientific_request_issued':False,
 'new_math_source_library':'libfile_fde3_f-7e182778147881919da4fa63c5d23fe1_8da960a3c0b48191a74898256d846263',
 'prior_full_preparation_library':'libfile_fde3_f-7efc550633dc8191bee8e00a5cd1782f_8da960a3c0b48191a74898256d846263',
 'private_input_full_packet_library':proto['input_checkpoint_library']}
ready_pin=put('READY_FOR_ROOT_REVIEW.json',ready)
# Byte-only gate across the entire declared closure; no runtime target import.
for item in files:
 assert pin(item['path'])=={k:item[k] for k in ('path','bytes','sha256')}
assert env['limits']==olde['limits']
assert proto['inputs']==oldp['inputs']
assert proto['runtime_inventory']==oldp['runtime_inventory']
assert {k:proto['sources'][k] for k in oldp['sources']}==oldp['sources']
review=put('COMPLETE_PREPARATION_BYTE_REVIEW.json',{
 'all45_declared_files_whole_bytes_verified':True,'full_closure_files':len(files),
 'full_closure_bytes':env['frozen_file_bytes'],'all4_input_packets_unchanged':True,
 'all13_original_helpers_unchanged':True,'two_new_math_modules_match_root_reviewed_SHA':True,
 'runtime_inventory_unchanged':True,'runtime_profile_delta_only_task_source_paths':True,
 'parent_limits_unchanged':True,'target_imports_or_numeric_functions':0,
 'new_ROOT_and_claim_absent':not ROOT.exists() and not CLAIM.exists()})
print(json.dumps({'ready':ready_pin,'request':req_pin,'protocol':proto_pin,
 'envelope':env_pin,'closure_files':len(files),'closure_bytes':env['frozen_file_bytes'],
 'source_byte_review':review,'free_bytes':free,'target_imports_or_calls':0}))
