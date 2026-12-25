"""Hash/AST preparation only. Never import or execute a scientific module."""
from pathlib import Path
import ast,collections,datetime,hashlib,json,os,sys,zipfile
ROOT=Path(__file__).resolve().parent
SOURCES=('prepare_inputs.py','head_programs.py','head_common.py','fit_heads.py','apply_heads.py','evaluate_heads.py',
 'resource_contract.py','bounded_io.py','child_entry.py','run_event.py','freeze_protocol.py','export_head196.py','qp_block_export.py',
 'event_io.py','io_contract.py','exact_graph.py','value_core.py','prior_evaluate.py','numeric_profile.py',
 'MATHEMATICAL_PROTOCOL.zh.md','REVISION_PLAN.zh.md')
PINNED=('checked_replay.py','legacy_task.py','joint_task.py','joint_deploy.py')
ARMS=('direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000')
HELPERS={'event_io.py':'c7fd188c0a0edd5a860d3a82b6909e92d4bf9e2bc16e14ab528c150af23b00b0',
 'io_contract.py':'2a2c928fe86f050b91afc34974088b6a564f09f00cde69339cdadd65e8a2044e',
 'exact_graph.py':'9f94551099b699562c22769e67b5433daed2c62de7ebdf66d7b1bfa077786e7a',
 'value_core.py':'2f0127f8c9207a15047ec1a46fb6ecefcede8eab64f24c9f616bb2d701c0e82f',
 'prior_evaluate.py':'07ac1c04718b0c4fca7eda23dd7c4d34891b1b163103a6ebb0d36787e2ff7d97',
 'numeric_profile.py':'2a010176d2cac5250e9f16cb212cc43141696a9152454e6e791a607f290dce99'}
def need(c,m):
 if not c:raise RuntimeError(m)
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def save(name,b):
 with (ROOT/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def main():
 need(str(ROOT)=='/tmp/wsp0b80-ownc-head196-rog-v2','fixed isolated root')
 need(all(not (ROOT/x).exists() for x in ('fit','applied','evaluation','execution','EXECUTE_ONCE.lock','PROTOCOL.json')),'unexecuted draft only')
 mr=(ROOT/'INPUT_MANIFEST.json').read_bytes();er=(ROOT/'EVALUATION_DECLARED_INPUTS.json').read_bytes()
 need(pin(mr)==dict(bytes=627135,sha256='5c2f36ae4f025fc0452bced297530a41eaabe64d28dab9a29e7875073c7213db'),'prepared input manifest')
 need(pin(er)==dict(bytes=1443187,sha256='d91124774eaf4749953d270de64bc32171d7d82c523bfc05d8ff39ebf2f4192a'),'prepared evaluation declaration')
 m,e=json.loads(mr),json.loads(er);cases=m['cases']
 need(len(cases)==len({x['output_name'] for x in cases})==305,'305 unique cases')
 need(collections.Counter(x['group'] for x in cases)==dict(development177=177,previous_validation64=64,new_confirmation64=64),'fixed groups')
 need(sum(x['states'] for x in cases)==134211 and sum(x['states'] for x in cases if x['fit'])==76984,'fixed row counts')
 need(all(x['fit']==(x['group']=='development177') for x in cases),'development fit only')
 need(len(m['inputs'])==1290 and len(m['fit_inputs'])==714 and len(e['declared_inputs'])==4880,'input counts')
 total=0
 for name,identity in m['inputs'].items():
  b=(ROOT/name).read_bytes();need(pin(b)==identity,'allowed input '+name);total+=len(b)
 need(total==29919854,'all allowed copied bytes')
 sources={};asts={}
 for name in SOURCES+tuple('pinned/'+x for x in PINNED):
  b=(ROOT/name).read_bytes();sources[name]=pin(b)
  if name.endswith('.py'):
   tree=ast.parse(b,filename=name);compile(tree,name,'exec');asts[name]=hashlib.sha256(ast.dump(tree).encode()).hexdigest()
 for name,sha in HELPERS.items():need(sources[name]['sha256']==sha,'unaltered helper '+name)
 for name in ('head_common.py','evaluate_heads.py'):
  tree=ast.parse((ROOT/name).read_bytes())
  found=[ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='ARMS' for t in n.targets)]
  need(found==[ARMS],'fixed seven arms')
 banned={'Actor','NumpyPolicy','predict','represent','own_graph','max_dp','load_context'}
 for name in ('head_common.py','head_programs.py','fit_heads.py','apply_heads.py','evaluate_heads.py'):
  for n in ast.walk(ast.parse((ROOT/name).read_bytes())):
   if isinstance(n,ast.Call):
    called=n.func.attr if isinstance(n.func,ast.Attribute) else n.func.id if isinstance(n.func,ast.Name) else ''
    need(called not in banned,'forbidden call '+name+':'+called)
   if isinstance(n,ast.Import):need(all(not v.name.startswith(('torch','jax','tensorflow')) for v in n.names),'unplanned ML runtime')
   if isinstance(n,ast.ImportFrom):need(not (n.module or '').startswith(('torch','jax','tensorflow')),'unplanned ML runtime')
 names=['INPUT_MANIFEST.json','EVALUATION_DECLARED_INPUTS.json','PREPARATION_RECEIPT.json',
  'COPIED_INPUT_ORIGINS.json','PRODUCER_PROVENANCE.json','PREPARE_ONLY_MCP_RECEIPT.json',
  'QUALIFICATION_BINDING.json','QUALIFICATION_SCIENTIFIC_COMPLETION_RECEIPT.json','inputs/ORIGINAL_NUMERIC_PROFILE.json']
 names+=sorted(str(x.relative_to(ROOT)) for x in (ROOT/'provenance').rglob('*.json'))
 metadata={name:pin((ROOT/name).read_bytes()) for name in names}
 linalg='/usr/lib/python3/dist-packages/numpy/linalg/_umath_linalg.cpython-314-x86_64-linux-gnu.so'
 numeric={linalg:pin(Path(linalg).read_bytes())}
 need(numeric[linalg]==dict(bytes=126592,sha256='31f694e81c9c35a59979e5cf00cf52b5724830564761bcf535f48879e0ea9a98'),'pinned eigh extension')
 stage_caps=dict(fit=dict(CPU_soft_seconds=240,CPU_hard_seconds=250,wall_seconds=300,output_bytes=67108864),
  applied=dict(CPU_soft_seconds=290,CPU_hard_seconds=300,wall_seconds=420,output_bytes=134217728),
  evaluation=dict(CPU_soft_seconds=290,CPU_hard_seconds=300,wall_seconds=450,output_bytes=260046848))
 p=dict(schema='hepta.own-c-head196.protocol.v2',event_root=str(ROOT),scientific_execution_requires_root_review=True,
  source_files=sources,source_AST_sha256=asts,metadata_files=metadata,additional_numeric_files=numeric,
  mathematical_contract='MATHEMATICAL_PROTOCOL.zh.md',sources_status='prepared/pinned; no scientific run',
  previous_failed_v1_protocol='17dea2a6e37279effef4ca690f742abf4970017b7966bb3711d1f96f715f5dad',
  previous_v1_stopped_before_teacher_Gram_fit=True,
  original_AST64_qualification=dict(commit='c03d9015622c5190432b2b436aeb31bf7fcc8200',
   protocol='e98e9725633dcc48dfc446f576c39adc52fdd7b82363fa11a210cf99ca6155f9',binding=metadata['QUALIFICATION_BINDING.json']),
  parent_e6_sha256='e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4',
  model=dict(fixed_core=True,fixed_W1=[48,85],fixed_b1=[48],edited_W2=[4,48],edited_b2=[4],deployed_words=196,dtype='little-endian binary64'),
  dataset=dict(worlds=305,states=134211,fit_worlds=177,fit_states=76984,audit_worlds=128,audit_states=57227,
   all_previously_exposed=True,new_worlds=0,same_historical_process_or_epoch=False))
 p.update(head_producer=dict(program='original NumpyPolicy AST @; exact partial evaluation of cached hidden',
  baseline_out4_and_out8_byte_identity=True,all_305_same_arithmetic_program_required=True,
  confirmation64_X85_words_checked=2448935,deployed_W2_C_contiguous=True,
  recorded_profile_sha256='184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8',
  full_historical_dispatch_or_FPE_identity_proven=False),
 objective=dict(residual_center='y minus actual original AST (W2 @ h)+b2; never phi49 theta0',
  phi='(tanh(original W1 @ X85 + b1),1)',regularization=0.001,lambda_hex=(0.001).hex(),world_head_weight='1/(4*177)',
  Q_teacher='saved own-C exact Q1..3 -> binary64; legal rows only',belief_teacher='log(clip own-p)-log1p(-clip own-p)',
  belief_clip=[2**-24,1-2**-24],shared_stored_symmetrized_Gram_RHS=True,Gram_arithmetic='pinned checked_mm only for statistics/surrogate',
  rho_squared='sum(Fraction(old theta[j,k])**2 for j<3,k<49)/4',serialized_exact_word_norm=True,
  max_fixed_shrinkages=4,fixed_shrink_factor=(1-2**-40).hex(),deployment_vs_surrogate_rounding_reported=True),
 arms=list(ARMS),direct=dict(method='shared-mu ball KKT',bracket_iterations_max=60,bisections=100,radial_unconstrained_clip=False),
 PGD=dict(trajectory_steps=2000,checkpoints=[20,100,500,2000],step='1/maxeig(shared A)',same_Gram=True,
  shared_prefix_cumulative_cost_reported=True,full_network_BP=False,Torch_calls=0),
 stored_QP_audit=dict(output='EXACT_QP_AUDIT_INPUTS.json',actual_serialized_word_differences=True,
  A_shape=[4,49,49],g_shape=[4,49],GRAM_shape=[4,49,49],head_major_layout=True,
  full_196_block_diagonal_A_and_GRAM_exported=True,actual_off_block_positive_zero_bytes_verified=True,
  per_head_A_g_GRAM_exported=True,one_shared_ball_and_mu=True,
  separate_exact_check_reuses_saved_A_g_parameters=True,upstream_auditor_commit='3398aaaede7cc9c127a501c554be7ddd4722604c'),
 safetensors_export=dict(dtype='F64',tensors={'network.w2':[4,48],'network.b2':[4]},scalar_words=196,
  parent_plus_seven_candidates=True,numeric_conversions=0,word_map_and_inverse_bytes_checked=True,
  live_runtime_patch_restore_adopt=0,formal_F64_runtime_qualification_is_separate=True),
 evaluation=dict(laws=['learned','independent'],semantics=['legacy','posterior_canonical'],payment='complete binary +/-1 PMF with task fees',
  loss_CVaR='95/100',baseline_E6_R3_reused=True,independent_payload_first_open='after seven parameters and all305 action tables sealed',
  teacher_maxDP=0,C_Bellman_witness_checks=305,C_regret_scope='same normalized legacy own/learned graph',
  C_teacher_payloads_unchanged=True,summary_compression='ALL_CASE_SUMMARIES.json.gz'),
 expected_counts=dict(hidden_rows=134211,cached_fit_hidden_reuse_rows=76984,baseline_out4_words=536844,baseline_out8_words=1073688,
  cached_parent_head_word_controls=134211,cached_parent_control_out4_words=536844,cached_parent_control_out8_words=1073688,
  actual_candidate_head_forwards=939477,surrogate_head_forwards=939477,legacy_DP=4270,canonical_DP=4270,complete_PMF=4270,
  baseline_values_reused=2440,baseline_PMF_reused=1220,learned_regret_identities=2135,full_Actor_calls=0,new_teacher_maxDP=0,new_worlds=0),
 total_caps=dict(CPU_seconds=900,wall_seconds=1200,memory_bytes=2147483648,output_bytes=536870912),stage_caps=stage_caps,
 resource_partition=dict(controller_CPU=[30,32],pre_fork_controller_CPU=[30,300],nominal_CPU_hard_sum=882,
  CPU_granularity_reserve_seconds=18,per_file_bytes=8388608,controller_metadata_bytes=16777216,
  six_process_log_bytes=50331648,allocated_output_bytes=528482304,output_reserve_bytes=8388608,
  three_precreated_stdin_gated_children=True,science_sequential=True,actual_shared_cgroup_verified_before_release=True,
  terminal_receipt_counts_own_bytes=True,cumulative_RUSAGE_CHILDREN_RSS_labeled=True,
  wall_scope='1200-second scientific completion/deadline; outer1260 includes failure cleanup and H teardown'),
 H=dict(host='rog',cpu_quota_percent=100,memory_max_bytes=2147483648,timeout_seconds=1260,nice=15),
 stop_policy=dict(automatic_retry=False,all_failures_retained=True,terminal_resource_check=True,adopted_parameters=False),
 quality_scope=dict(finite_fixed_exposed_data=True,model_compute_price_available=False,production_NDU_qualified=False,automatic_adoption=False),
 cloud_reason='ROG matches recorded original NumPy/BLAS producer; cloud is not claimed unavailable; no GPU allocation',
 preparation=dict(allowed_files_verified=len(m['inputs']),allowed_bytes_verified=total,hidden=0,fitting=0,Actor=0,DP=0,
  independent_evaluation_payload_reads=0,syntax_compile_only=True))
 pp=save('PROTOCOL.json',jb(p))
 env={k:'1' for k in ('BLIS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS')}
 env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0',CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='',ROCR_VISIBLE_DEVICES='')
 launch=dict(host='rog',executable='/usr/bin/python3',args=['-B',str(ROOT/'run_event.py'),str(ROOT),pp['sha256']],cwd=str(ROOT),
  idempotency_key='wsp0b80-ownc-head196-originalast-v2-reviewed-once',nice=15,cpu_quota_percent=100,memory_max_bytes=2147483648,
  timeout_seconds=1260,env=env)
 lp=save('PREPARED_LAUNCH.json',jb(launch))
 need('numpy' not in sys.modules and 'torch' not in sys.modules,'no scientific runtime in preparation')
 save('FREEZE_RECEIPT.json',jb(dict(schema='hepta.own-c-head196.preexecution-freeze.v2',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
  protocol=pp,prepared_launch=lp,source_files=sources,metadata_files=metadata,no_scientific_execution=True,
  changes_require_new_versioned_review=True,freeze_python=sys.version,preparation=p['preparation'])))
 members=sorted(set(sources)|set(metadata)|{'PROTOCOL.json','PREPARED_LAUNCH.json','FREEZE_RECEIPT.json'})
 save('REVIEW_MANIFEST.json',jb(dict(files={n:pin((ROOT/n).read_bytes()) for n in members},no_scientific_execution=True,
  scope='source/protocol/identity metadata; allowed model/world/teacher arrays retained in pinned remote inputs')))
 members.append('REVIEW_MANIFEST.json')
 archive='Hepta_OwnC_Head196_OriginalAST_v2_Preexecution_Review_20261221_0b80.private.zip'
 with zipfile.ZipFile(ROOT/archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name in sorted(members):
   info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100600<<16
   z.writestr(info,(ROOT/name).read_bytes())
 with zipfile.ZipFile(ROOT/archive) as z:need(z.testzip() is None,'complete review ZIP CRC')
 ap=pin((ROOT/archive).read_bytes())
 save('REVIEW_ARCHIVE_RECEIPT.json',jb(dict(filename=archive,**ap,members=len(members),protocol=pp,no_scientific_execution=True)))
 print(json.dumps(dict(protocol=pp,archive=dict(filename=archive,**ap),members=len(members),no_scientific_execution=True)),flush=True)
if __name__=='__main__':main()
