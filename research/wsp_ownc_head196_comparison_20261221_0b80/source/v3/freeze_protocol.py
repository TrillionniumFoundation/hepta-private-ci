"""Hash/AST continuation freeze; no scientific module execution."""
from pathlib import Path
import ast,datetime,hashlib,json,os,sys,zipfile
ROOT=Path(__file__).resolve().parent
V2='63660e7e2d6db0ebe8c381090abec90f758e880d968cb8b5c82753d1ef768817'
ARMS=('direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000')
SOURCES=('prepare_inputs.py','complete_preparation_v2.py','head_programs.py','head_common.py','reuse_blocks.py','apply_heads.py','evaluate_heads.py',
 'resource_contract.py','bounded_io.py','child_entry.py','run_event.py','freeze_protocol.py','event_io.py','io_contract.py',
 'exact_graph.py','value_core.py','prior_evaluate.py','numeric_profile.py','MATHEMATICAL_PROTOCOL.zh.md','REVISION_DIFF.zh.md',
 'pinned/checked_replay.py','pinned/legacy_task.py','pinned/joint_task.py','pinned/joint_deploy.py',
 'v2_reference/apply_heads.py','v2_reference/evaluate_heads.py','v2_reference/run_event.py','v2_reference/PROTOCOL.json','v2_reference/MATHEMATICAL_PROTOCOL.zh.md')
def need(c,m):
 if not c:raise RuntimeError(m)
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def save(name,b):
 with (ROOT/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def main():
 need(str(ROOT)=='/home/qian-qi/wsp0b80-ownc-head196-continuation-v3','fixed home root')
 need(all(not (ROOT/n).exists() for n in ('applied','evaluation','execution','EXECUTE_ONCE.lock','PROTOCOL.json')),'unexecuted continuation')
 m=json.loads((ROOT/'INPUT_MANIFEST.json').read_bytes());reuse=json.loads((ROOT/'REUSE_MANIFEST.json').read_bytes());binding=json.loads((ROOT/'CONTINUATION_BINDING.json').read_bytes())
 need(len(m['cases'])==305 and sum(c['states'] for c in m['cases'])==134211,'same fixed305')
 need(len(m['inputs'])==7439 and m['apply_inputs']==m['inputs'] and not m['fit_inputs'],'copied inputs; no fitting domain')
 need(len(reuse['cases'])==301 and sum(x['states'] for x in reuse['cases'].values())==132478,'exact completed prefix')
 need(reuse['remaining_worlds']==[dict(name='confirmation_060',states=295),dict(name='confirmation_061',states=672),dict(name='confirmation_062',states=173),dict(name='confirmation_063',states=593)],'fixed unfinished suffix')
 need(binding['original_protocol_sha256']==V2 and binding['new_candidate_head_forwards']==12131,'same fit and fixed counts')
 total=0
 for name,p in m['inputs'].items():
  b=(ROOT/name).read_bytes();need(pin(b)==p,'prepared input '+name);total+=len(b)
 fit_seal=json.loads((ROOT/'fit/SEALED_PARAMETERS.json').read_bytes());need(set(fit_seal['candidates'])==set(ARMS),'same seven candidates')
 need(pin((ROOT/'fit/SEALED_PARAMETERS.json').read_bytes())==binding['parameters_seal'],'original parameter seal')
 source={};trees={}
 for name in SOURCES:
  b=(ROOT/name).read_bytes();source[name]=pin(b)
  if name.endswith('.py'):trees[name]=ast.parse(b,filename=name);compile(trees[name],name,'exec')
 old=json.loads((ROOT/'v2_reference/PROTOCOL.json').read_bytes());need(pin((ROOT/'v2_reference/PROTOCOL.json').read_bytes())['sha256']==V2,'original protocol bytes')
 unchanged=('head_programs.py','head_common.py','event_io.py','io_contract.py','exact_graph.py','value_core.py','prior_evaluate.py','numeric_profile.py',
  'pinned/checked_replay.py','pinned/legacy_task.py','pinned/joint_task.py','pinned/joint_deploy.py')
 for name in unchanged:need(source[name]==old['source_files'][name],'unchanged arithmetic/helper '+name)
 def selected(tree,target,has_call=None):
  xs=[]
  for n in ast.walk(tree):
   if isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id==target:
    if has_call is None or any(isinstance(t,ast.Call) and isinstance(t.func,ast.Attribute) and t.func.attr==has_call for t in ast.walk(n)):xs.append(n)
  need(len(xs)==1,'one selected numeric loop');return ast.dump(xs[0])
 need(selected(trees['apply_heads.py'],'arm','cached_head')==selected(trees['v2_reference/apply_heads.py'],'arm','cached_head'),'same new-head arithmetic loop')
 need(selected(trees['evaluate_heads.py'],'case')==selected(trees['v2_reference/evaluate_heads.py'],'case'),'identical305 evaluation loop')
 def aggregate(tree):return ast.dump(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='aggregate'))
 need(aggregate(trees['evaluate_heads.py'])==aggregate(trees['v2_reference/evaluate_heads.py']),'same aggregation')
 banned={'Actor','NumpyPolicy','predict','represent','own_graph','max_dp','load_context','solve','seal_theta'}
 for name in ('apply_heads.py','evaluate_heads.py','reuse_blocks.py'):
  for n in ast.walk(trees[name]):
   if isinstance(n,ast.Call):
    call=n.func.attr if isinstance(n.func,ast.Attribute) else n.func.id if isinstance(n.func,ast.Name) else ''
    need(call not in banned,'no fitting/Actor/planner call')
    if name=='reuse_blocks.py':need(call not in {'baseline','cached_head','teacher','reconstruct','load_network'},'no reused-block neural call')
 metadata_names=['INPUT_MANIFEST.json','REUSE_MANIFEST.json','CONTINUATION_BINDING.json','EVALUATION_DECLARED_INPUTS.json',
  'COPIED_INPUT_ORIGINS.json','PREPARATION_RECEIPT.json','PREPARATION_MCP_RECEIPTS.json']
 metadata_names+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'provenance').rglob('*.json'))
 metadata={name:pin((ROOT/name).read_bytes()) for name in metadata_names}
 linalg='/usr/lib/python3/dist-packages/numpy/linalg/_umath_linalg.cpython-314-x86_64-linux-gnu.so'
 additional={linalg:pin(Path(linalg).read_bytes())};need(additional==old['additional_numeric_files'],'unchanged numeric extension')
 stage=dict(applied=dict(CPU_soft_seconds=180,CPU_hard_seconds=200,wall_seconds=240,output_bytes=134217728),
  evaluation=dict(CPU_soft_seconds=290,CPU_hard_seconds=300,wall_seconds=600,output_bytes=260046848))
 protocol=dict(schema='hepta.own-c-head196.continuation-protocol.v3',event_root=str(ROOT),scientific_execution_requires_root_review=True,
  source_files=source,metadata_files=metadata,additional_numeric_files=additional,fit_binding=binding,
  original_failed_event=dict(job='1a29ac319f9-d253-652a',protocol=V2,fit_completed=True,application_incomplete=True,evaluation_started=False,
   actual_failure='ROG /tmp inode exhaustion; original event remains failed',old_terminal_profile_available=False,old_exact_total_resource_cost_available=False),
  dataset=dict(worlds=305,states=134211,all_previously_exposed=True,new_worlds=0,reused_complete_worlds=301,reused_states=132478,new_application_worlds=4,new_application_states=1733),
  arms=list(ARMS),new_fitting=0,new_optimization=0,parameters_unchanged=True,new_candidate_selection=0,
  head_program='original AST @; unchanged source, shape and seven sealed F64 theta arrays',
  old_profile_scope='original apply passed entry profile; no old terminal profile or exact total resource cost recovered',
  reuse_validation=dict(source_bytes=True,all301_HEAD_SUMMARY=True,all_seven_TAIL_and_action_arrays=True,parent_actions=True,necessary_H_OUT0_targets=True,
   action_decodes_from_saved_Q_only=True,old_cached_parent_controls_bound_by_original_source=True,new_hidden_or_head_calls_for_reused_blocks=0),
  unchanged_AST_checks=dict(new_candidate_head_loop=True,all305_evaluation_loop=True,evaluation_aggregation=True,unchanged_helpers=list(unchanged)),
  repeated_partial_world=dict(name='confirmation_060',states=295,already_saved_candidate_arms=4,min_repeated_candidate_calls=1180,min_repeated_hidden_rows=295,min_repeated_parent_controls=295),
  expected_new_counts=dict(hidden_reconstructions=1733,cached_parent_controls=1733,candidate_head_forwards=12131,surrogate_head_forwards=12131,
   qualified_X85_words=147305,reused_parent_action_decodes=132478,reused_candidate_action_decodes=927346,
   full_Actor_calls=0,fit_steps=0,legacy_DP=4270,canonical_DP=4270,complete_PMF=4270,baseline_values_reused=2440,baseline_PMF_reused=1220,learned_regret_identities=2135,new_teacher_maxDP=0),
  action_seal=dict(schema='hepta.own-c-head196.all-actions-sealed.v3',worlds=305,candidate_and_parent_action_tables=2440,explicit_old_new_block_provenance=True,
   independent_evaluation_payload_first_open='only after all305 actions sealed under this continuation and original parameter seal'),
  total_caps=dict(CPU_seconds=600,wall_seconds=900,memory_bytes=2147483648,output_bytes=536870912),stage_caps=stage,
  resources=dict(controller_CPU=[30,32],prefork_CPU=[30,300],two_precreated_gated_children=True,nominal_CPU_hard_sum=532,CPU_granularity_reserve=68,
   per_file_bytes=8388608,controller_metadata_bytes=16777216,four_log_bytes=33554432,allocated_output_bytes=444596224,
   hard_output_reserve_bytes=92274688,home_min_free_bytes=10737418240,home_min_free_inodes=50000,home_capacity_is_observed_not_reserved=True,
   output_scope='new applied/evaluation/execution and lock; prepared fit/reuse/input copies separate',wall_scope='900 completion/deadline; outer960 permits failed cleanup and H teardown'),
  H=dict(host='rog',cpu_quota_percent=100,memory_max_bytes=2147483648,timeout_seconds=960,nice=15),
  quality=dict(stored_Gram_optimum_not_NDU_optimum=True,all_quality_regressions_retained=True,compute_prices_unknown=True,production_NDU_qualified=False,adopt=False),
  cloud_reason='same recorded original NumPy/BLAS producer as sealed artifacts; cloud availability is not denied',
  preparation=dict(copied_files=len(m['inputs']),copied_bytes=total,hidden=0,head=0,fit=0,DP=0,independent_payload_reads=0))
 pp=save('PROTOCOL.json',jb(protocol))
 env={k:'1' for k in ('BLIS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS')}
 env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0',CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='',ROCR_VISIBLE_DEVICES='')
 launch=dict(host='rog',executable='/usr/bin/python3',args=['-B',str(ROOT/'run_event.py'),str(ROOT),pp['sha256']],cwd=str(ROOT),
  idempotency_key='wsp0b80-ownc-head196-continuation-v3-reviewed-once',nice=15,cpu_quota_percent=100,memory_max_bytes=2147483648,timeout_seconds=960,env=env)
 lp=save('PREPARED_LAUNCH.json',jb(launch))
 need('numpy' not in sys.modules and 'torch' not in sys.modules,'no scientific import during freeze')
 save('FREEZE_RECEIPT.json',jb(dict(schema='hepta.own-c-head196.continuation-freeze.v3',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
  protocol=pp,prepared_launch=lp,source_files=source,metadata_files=metadata,no_scientific_execution=True,changes_require_new_versioned_review=True,
  unchanged_AST_checks=protocol['unchanged_AST_checks'],preparation=protocol['preparation'])))
 names=sorted(set(source)|set(metadata)|{'PROTOCOL.json','PREPARED_LAUNCH.json','FREEZE_RECEIPT.json'})
 save('REVIEW_MANIFEST.json',jb(dict(files={n:pin((ROOT/n).read_bytes()) for n in names},no_scientific_execution=True)))
 names.append('REVIEW_MANIFEST.json')
 archive='Hepta_OwnC_Head196_Continuation_v3_Preexecution_Review_20261221_0b80.private.zip'
 with zipfile.ZipFile(ROOT/archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name in sorted(names):
   info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100600<<16
   z.writestr(info,(ROOT/name).read_bytes())
 with zipfile.ZipFile(ROOT/archive) as z:need(z.testzip() is None,'review CRC')
 ap=pin((ROOT/archive).read_bytes());save('REVIEW_ARCHIVE_RECEIPT.json',jb(dict(filename=archive,**ap,members=len(names),protocol=pp,no_scientific_execution=True)))
 print(json.dumps(dict(protocol=pp,archive=dict(filename=archive,**ap),members=len(names),no_scientific_execution=True)),flush=True)
if __name__=='__main__':main()
