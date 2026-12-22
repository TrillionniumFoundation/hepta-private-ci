"""Prepare a static ACT40 review bundle; performs file/metadata copying only."""
from pathlib import Path
import json,hashlib,shutil,zipfile,time
BASE=Path('/tmp/wsp-20a6-literature-recovery')
OUT=BASE/'act40_capture_plan_v1'
def rawpin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def pin(p):return {'path':str(p),**rawpin(p.read_bytes())}
def write(p,x):p.write_text(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n')
source=BASE/'act_training_source_audit_v1/sources'
contracts={
'closed_source':BASE/'act_closed40_cache_audit_v1/closed_action_source.private.json',
'actual_job':BASE/'act_closed40_cache_audit_v1/current_job.private.json',
'candidate':BASE/'act40_price_compatibility_v1/inputs/candidate.private.json',
'current_adapter':BASE/'act_explicit_numeric_v1/inputs/current_adapter.safetensors',
'base_state_inventory':BASE/'act_explicit_numeric_v1/inputs/BASE_STATE_INVENTORY.json',
'original_base_manifest':source/'original_base_manifest.private.json',
'ACT40_label_cache_audit':BASE/'act_closed40_cache_audit_v1/RESULT_PRIVATE.json',
'ACT40_target_compatibility':BASE/'act40_price_compatibility_v1/RESULT_PRIVATE.json',
'PRICE_class_certificate':BASE/'act40_price_compatibility_v1/inputs/PRICE_CERTIFICATE_RESULT.json',
'actual_controller':BASE/'act_closed40_cache_audit_v1/actual_job_resident.py'
}
for name in ('resident_model.py','original_model.py','upstream_laya_common.py','resident_train.py','resident_predict.py','resident_training_v2.py','resident_training_v8.py','resident_closed_action_training.py','resident_action_v2_research.py','resident_action_v2_closed_source.py'):
 contracts['source_'+name]=source/name
inputs=OUT/'bound_inputs';inputs.mkdir(exist_ok=False)
copied={}
for key,p in contracts.items():
 if not p.is_file():raise ValueError('Missing already-observed source: '+str(p))
 target=inputs/(key+'.'+('safetensors' if p.suffix=='.safetensors' else 'py' if p.suffix=='.py' else 'json'))
 target.write_bytes(p.read_bytes());copied[key]={'original':pin(p),'copy':pin(target)}
s=json.loads(contracts['closed_source'].read_text());c=json.loads(contracts['candidate'].read_text());j=json.loads(contracts['actual_job'].read_text())
flat=[x for pair in s['pair_row_ids'] for x in pair]
if len(flat)!=40 or len(set(flat))!=40 or set(flat)!=set(s['calibration_row_ids']):raise ValueError('Fixed exact40 row membership')
if hashlib.sha256(contracts['current_adapter'].read_bytes()).hexdigest()!=c['adapter_sha256']:raise ValueError('Actual adapter binding')
rows={r['row_id']:r for r in s['closed_source']['rows']}
row_manifest=[{'position':i,'pair':i//2,'position_in_pair':i%2,'row_id':rid,'input_id':rows[rid]['input_id'],'parent_correct':rows[rid]['parent_correct'],'target_class':rows[rid]['target_class']} for i,rid in enumerate(flat)]
write(OUT/'ORDERED40_PRIVATE.json',row_manifest)
missing={}
for name in ('dataset.py','resident_evaluate.py','resident_owner_consume.py','resident_owner_predict.py'):
 rel='learn/laya_cell/'+name
 missing[name]={'remote_path':j['runtime_directory']+'/'+rel,'expected_sha256':j['runtime_sha256'][rel],'status':'FULL_SOURCE_READ_UNAVAILABLE_TRANSPORT_FAILURE_RETAINED'}
plan={
'schema':'hepta.actual40.capture-and-head-comparison.static-plan.v1','status':'FOR_REVIEW_NOT_EXECUTION_READY','scientific_execution_authorized':False,
'scientific_execution_counts':{'new_backbone_rows':0,'new_head_rows':0,'optimizer_steps':0,'new_candidates':0},
'bound_files':copied,'ordered_rows':pin(OUT/'ORDERED40_PRIVATE.json'),
'method':pin(OUT/'MINIMAL_EXECUTION_BOUNDARY_AND_COMPARISON_FOR_REVIEW_ZH.md'),
'current_candidate_id':c['candidate_id'],'parent_id':c['parent_id'],'adapter_sha256':c['adapter_sha256'],'base_id':c['base_id'],
'actual_runtime':j['runtime_directory'],'actual_python':j['python'],
'primary_target':'FROZEN_PARENT_ANSWER_CORRECTNESS_ACT_VS_ESCALATE',
'auxiliary_target_not_fitted':'CURRENT_FROZEN_CALIBRATED_PRICE_CORRECTNESS_FROM_THIS_CAPTURE',
'capture':{'fixed_pairs':20,'unique_seen_rows':40,'full_model_calls':20,'new_encoder_rows':40,'backward_calls':0,'optimizer_steps':0,
'raw_input_only':True,'mode':'original closed-action first-pair forward, global grad enabled, model.eval through cell.train(True), original action-only requires_grad',
'replay_control_calls':20,'replay_control_rows':40,'control':'exact stored-word equality of cached base2+factorized current A/B with same-forward current output; stop on any mismatch',
'outputs':['input772','Z256','H256','H64','pre_LoRA_baseACT2','current_ACT2','raw_PRICE_logits7','raw_PRICE_probabilities7','calibrated_PRICE_probabilities7','all_encoding_arrays','numeric_profile','full_identity_and_cost']},
'proposed_capture_success_ceiling':{'CPU_seconds':120,'wall_seconds':180,'status':'PROPOSAL_REQUIRES_COMPLETE_OWNER_REVIEW_NO_LAUNCH_AUTHORITY'},
'comparison_proposal':{'support':'canonical rank1 contrast, fixed B=(1/2,-1/2), trainable A64 only','radius_d':'2^-8','internal_guard':'1-2^-20','lambda':'1/64','teacher_margin':'2*T*sign(parent_correct)',
'objective':'0.5/40 * sum(((base_margin+H64*d)/T-2*sign)^2) + lambda/(2*r^2)*||d||^2',
'methods':['sphere KKT, max64 multiplier bisections','fixed1024-step projected gradient with analytic conservative L'],
'gradient_checkpoints':[0,16,64,256,1024],'selection':'only exact TRAIN objective and complete original protection/norm gates, earliest ties','history_Adam_role':'descriptive actual66-factor CE endpoint, not matched same-objective baseline','not_yet_frozen':True},
'controls':['CURRENT_ACTUAL','CONSTANT_ESCALATE','CONSTANT_ACT'],'data_scope':'Original40 actual training rows; no heldout/generalization claim',
'memory':{'F32_state_storage_lower_bound_bytes':1287635992,'old_GPU_allocated_bytes':1591958016,'old_GPU_reserved_bytes':1621098496,'old_process_RSS_bytes':1839026176,'RSS_plus_GPU_is_invalid':True,'loader_staging_cap_is_not_total_peak':True,'capture_admission_proven':False},
'resource_contract':{'prefer_normal_HeptaRuntime_cloud_when_legally_available':True,'old_Kaggle_ACT_UNKNOWN_not_retried':True,'foreign_Colab_allocation_not_adopted':True,'trainer_8GiB_PSI_gate_not_waived':True,'new_role_requires_source_audited_owner_and_fresh_admission':True,'no_persistent_loaded_resident_assumed':True},
'unclosed_source_reads':missing,'read_failure_files':[pin(p) for p in sorted(OUT.glob('READ_FAILURE_*.json'))],
'limitations':['No original116 source-file content re-verification by this plan','No current40 logits/hidden data exists yet','No assertion that current-calibrated correctness is original ACT contract','No claim of market NDU/economic improvement or deployment','No scientific function/remote worker launched']
}
write(OUT/'PLAN_FOR_REVIEW.json',plan)
safe=OUT/'safe_publication_v1';safe.mkdir(exist_ok=False)
shutil.copyfile(OUT/'MINIMAL_EXECUTION_BOUNDARY_AND_COMPARISON_FOR_REVIEW_ZH.md',safe/'METHOD_FOR_REVIEW_ZH.md')
summary={k:v for k,v in plan.items() if k not in ('bound_files','ordered_rows','read_failure_files','unclosed_source_reads')}
summary['bound_file_hashes']={k:{t:v['original'][t] for t in ('bytes','sha256')} for k,v in copied.items()}
summary['unavailable_source_names']=list(missing)
summary['private_rows_excluded']=True
write(safe/'PUBLIC_PLAN_FOR_REVIEW.json',summary)
for n in ('resident_budget.py','resident_launch.py'):
 shutil.copyfile(OUT/n,safe/n)
shutil.copyfile(OUT/'prepare_review_bundle.py',safe/'prepare_review_bundle.py')
write(safe/'MANIFEST.json',{'files':[pin(p) for p in sorted(safe.iterdir()) if p.is_file()]})
for name,root in [('ACT40_CaptureAndComparison_Plan_COMPLETE_PRIVATE_v1.zip',OUT),('ACT40_CaptureAndComparison_Plan_SAFE_v1.zip',safe)]:
 files=sorted(p for p in root.rglob('*') if p.is_file() and p.suffix!='.zip' and (root==safe or not p.is_relative_to(safe)))
 with zipfile.ZipFile(OUT/name,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for p in files:z.write(p,str(p.relative_to(root)))
 print(json.dumps(pin(OUT/name)))
print(json.dumps({'plan':pin(OUT/'PLAN_FOR_REVIEW.json'),'science_executed':False,'note':'Only prior bytes, existing row metadata and proposed method packaged; metadata construction cost not a model experiment.'}))

