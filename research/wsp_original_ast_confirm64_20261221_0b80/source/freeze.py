"""Freeze source/input identity and one launch, without numerical imports."""
from pathlib import Path
import ast,datetime,hashlib,json,os,zipfile
ROOT=Path('/tmp/wsp0b80-confirm64-original-ast-v2')
SOURCES=('prepare_inputs.py','prepare_policy_bindings.py','freeze.py','allowed_actor.py','numeric_profile.py',
 'qualification_common.py','rebuild_actor.py','compare_baselines.py','run_event.py','event_io.py','io_contract.py',
 'copy_prepared.py','child_entry.py','bounded_io.py',
 'value_core.py','exact_graph.py','pinned/joint_deploy.py','pinned/joint_task.py','pinned/legacy_task.py',
 'provenance/old_construct.py','provenance/old_evaluate.py')
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def save(name,b):
 with (ROOT/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return pin(b)
def checked(name,identity):
 b=(ROOT/name).read_bytes();assert pin(b)==identity,name;return b
def main():
 assert Path(__file__).resolve().parent==ROOT and not (ROOT/'actor').exists() and not (ROOT/'PROTOCOL.json').exists()
 mp=dict(bytes=160701,sha256='47c5d058b6cd4741af5939c9df101e70343c555764b751eb92c6b289e3cffaf9')
 dp=dict(bytes=216349,sha256='76661dded611b65416727f3e548444b99c29b0dc67bfc05a9e23fb37acabd707')
 bp=dict(bytes=34814,sha256='3d960c3947807034ca86523a9ae08b7d834544858e843a3c6dda3047ed8da650')
 m=json.loads(checked('INPUT_MANIFEST.json',mp));d=json.loads(checked('DECLARED_COMPARISON_INPUTS.json',dp))
 bindings=json.loads(checked('EVALUATION_POLICY_BINDINGS.json',bp));assert len(bindings['files'])==128
 for name,identity in m['files'].items():checked(name,identity)
 for name,identity in bindings['source'].items():checked(name,identity)
 sources={};asts={}
 for name in SOURCES:
  b=(ROOT/name).read_bytes();tree=ast.parse(b,filename=name);compile(tree,name,'exec')
  sources[name]=pin(b);asts[name]=hashlib.sha256(ast.dump(tree).encode()).hexdigest()
 aux={name:pin((ROOT/name).read_bytes()) for name in ('INPUT_MANIFEST.json','DECLARED_COMPARISON_INPUTS.json',
  'EVALUATION_POLICY_BINDINGS.json','PREPARATION_RECEIPT.json','PROTOCOL_REVIEW.zh.md','provenance/CANDIDATE_OUTPUT_MANIFEST.json',
  'COPY_PREPARED_RECEIPT.json','RESOURCE_DIFF.zh.md','prior/V1_PROTOCOL.json','prior/rebuild_actor.py','prior/compare_baselines.py')}
 assert len(set(d['files'])|set(bindings['files']))==1282
 scientific_AST={}
 for name in ('rebuild_actor.py','compare_baselines.py'):
  loops=[]
  for file in (ROOT/name,ROOT/'prior'/name):
   tree=ast.parse(file.read_bytes());main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
   loop=next(n for n in ast.walk(main) if isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id=='case')
   loops.append(ast.dump(loop))
  assert loops[0]==loops[1],name
  scientific_AST[name]=hashlib.sha256(loops[0].encode()).hexdigest()
 p=dict(schema='hepta.originalast64.protocol.v2',root=str(ROOT),epoch='originalast64_0b80_20261221_v2',
  frozen_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat(),root_review_required=True,
  supersedes_unexecuted_protocol_sha256='95097fcbb8754a66bb8bef1e05bf9a39152c125d1b61a74f8a3c816524837cc4',
  resource_only_revision=True,scientific_case_loop_AST_unchanged=scientific_AST,
  sources=sources,source_AST_sha256=asts,auxiliary_files=aux,input_manifest=mp,declared_comparison=dp,evaluation_policy_bindings=bp,
  original_worlds=64,original_states=28811,full_Actor_calls=57622,extra_public_feature_rows=28811,
  models=m['model_sha256'],original_numeric_profile_sha256='184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8',
  source_selection='fixed original AST; no MM, no case/backend selection',
  order=['full_original_E6_R3_Actor64','seal_every_new_forward_action_X85','then_read_old_checked_and_evaluation_payloads'],
  comparison_rule='if either parent action differs in a world, recompute BOTH parents under BOTH laws; otherwise exact reuse',
  old_reference_files=1282,old_reference_payloads_read_at_freeze=0,
  maximum_new_legacy_DP=256,maximum_new_canonical_DP=256,maximum_new_complete_PMF=256,
  old_PMF_validation=256,full_forward_word_comparisons=2881100,first_legal_decodes=115244,
  teacher_maxDP=0,fit=0,new_worlds=0,new_candidates=0,adopt=0,
  stage_caps={name:dict(CPU_soft_seconds=240,CPU_hard_seconds=250,wall_seconds=430,output_bytes=100663296,file_bytes=8388608) for name in ('actor','comparison')},
  controller_caps=dict(CPU_soft_seconds=30,CPU_hard_after_both_forks_seconds=32,pre_fork_CPU_hard_seconds=250,
   pre_fork_default_fatal_SIGXCPU=True,metadata_bytes=16777216,includes_EXECUTE_ONCE_lock=True,
   four_log_files_bytes=33554432,per_log_bytes=8388608,two_children_stdin_gated=True,
   nominal_hard_CPU_sum_seconds=532,nominal_artifact_allocation_bytes=251658240),
  total_caps=dict(CPU_seconds=600,wall_seconds=900,memory_bytes=2147483648,output_bytes=268435456),
  no_automatic_retry=True,original_checked64_and_v1_unchanged=True,production_NDU_qualified=False)
 pp=save('PROTOCOL.json',jb(p))
 env={k:'1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')}
 env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0',CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='',ROCR_VISIBLE_DEVICES='')
 launch=dict(host='rog',executable='/usr/bin/python3',args=['-B',str(ROOT/'run_event.py'),str(ROOT),pp['sha256']],cwd=str(ROOT),
  idempotency_key='wsp0b80-confirm64-original-ast-reviewed-once-v2',nice=15,cpu_quota_percent=100,memory_max_bytes=2147483648,timeout_seconds=930,env=env)
 lp=save('PREPARED_LAUNCH.json',jb(launch))
 save('FREEZE_RECEIPT.json',jb(dict(protocol=pp,launch=lp,source_files=len(sources),NumPy_imports=0,Actor=0,teacher=0,fit=0,DP=0,new_worlds=0)))
 members=sorted(set(m['files'])|set(sources)|set(aux)|{'PROTOCOL.json','PREPARED_LAUNCH.json','FREEZE_RECEIPT.json'})
 save('REVIEW_MANIFEST.json',jb(dict(files={n:pin((ROOT/n).read_bytes()) for n in members},old_reference_payloads_included=False,numerical_execution=False)))
 members.append('REVIEW_MANIFEST.json');name='Hepta_Confirm64_Original_AST_ResourceV2_Preexecution_20261221_0b80.private.zip'
 with zipfile.ZipFile(ROOT/name,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for n in sorted(members):
   info=zipfile.ZipInfo(n,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100600<<16;z.writestr(info,(ROOT/n).read_bytes())
 record=dict(filename=name,**pin((ROOT/name).read_bytes()),members=len(members),protocol=pp,old_reference_payloads_included=False,numerical_execution=False)
 save('REVIEW_ARCHIVE_RECEIPT.json',jb(record));print(json.dumps(record),flush=True)
if __name__=='__main__':main()
