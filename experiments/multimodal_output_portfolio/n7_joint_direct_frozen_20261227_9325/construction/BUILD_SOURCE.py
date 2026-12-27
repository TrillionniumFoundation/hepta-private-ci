"""Freeze G/R code and both actual checkpoints before any new candidate output."""
from pathlib import Path
import json,sys,os,ast,hashlib,zipfile,shutil
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1')
OLD=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v3')
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def raw(p,cap,want=None):
 p=Path(p);assert p.is_absolute() and not any(x.is_symlink() for x in (p,*p.parents))
 a=p.stat();assert p.is_file() and a.st_nlink==1 and a.st_size<=cap
 b=p.read_bytes();c=p.stat()
 assert all(getattr(a,k)==getattr(c,k) for k in ('st_dev','st_ino','st_size','st_nlink','st_mtime_ns','st_ctime_ns'))
 if want is not None:assert pin(b)=={k:want[k] for k in ('bytes','sha256')}
 return b
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def write(p,b):
 p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert raw(p,max(len(b),1))==b
 d=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(d)
 finally:os.close(d)
 return {'path':str(p),**pin(b)}
spec=json.load(sys.stdin);mf=raw(OLD/'frozen_source/SOURCE_MANIFEST.json',1<<20)
assert pin(mf)['sha256']=='d9c3b7c7071398c870b1cf8c90916287e7274c9b516f395dd1562194d285956c'
for n,p in json.loads(mf)['files'].items():raw(OLD/'frozen_source'/n,4<<20,p)
gr=json.loads(raw(spec['original_G_R']['path'],1<<20,spec['original_G_R']))
assert gr['passed'] and gr['R_payloads_read_in_full']==112 and gr['T_barrier_active']
assert not (OLD/'first_target_install_r3').exists()
g_binding=json.loads(raw(gr['generation_binding']['path'],1<<20,gr['generation_binding']))
g=json.loads(raw(g_binding['result']['path'],16<<20,g_binding['result']))
assert g['passed'] and g['stage']=='G' and g['study']['scientific_target_source_reads']==0
public=gr['public_binding']['rows'];assert len(public)==7
weights=[];fees=[]
for i,row in enumerate(public):
 episode=row['episode_id'];participant=row['participant_id'];assert (participant=='P17')==(i<4)
 obs=g['study']['inputs'][episode]['observation_identity']
 weights.append({'episode_id':episode,'participant_id':participant,'observation_identity':obs,
  'numerator':'1','denominator':'8' if participant=='P17' else '6'})
 values=list(g['study']['predictions'][episode].values())
 assert len(values)==4 and all(v['fees']==values[0]['fees'] for v in values)
 fees.append(values[0]['fees'])
candidates={}
for name,item in spec['candidates'].items():
 cp=json.loads(raw(item['checkpoints']['path'],16384,item['checkpoints']));a=cp['after']
 assert cp['frozen_base_identity']=='f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66'
 assert cp['frozen_kernel_identity']=='6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666'
 assert a['all_eleven_arrays_read_back'] and len(a['blocks'])==11
 npz={'path':str(Path(item['checkpoints']['path']).parent/a['file']),'bytes':a['bytes'],'sha256':a['sha256']}
 raw(npz['path'],1<<20,npz)
 reader=json.loads(raw(item['independent_readback']['path'],16384,item['independent_readback']))
 assert reader['passed'] is True
 candidates[name]={'npz':npz,'blocks':a['blocks'],'actuator_identity':a['actuator_identity'],
  'critic_identity':a['critic_identity'],'beta_hex':float(1).hex(),
  'actuator_source_manifest_sha256':'d0001b60af78ef8d1a6e1d873a191f8616f9c83ae0136856d89c3652263c2850',
  'original_checkpoint_report':item['checkpoints'],'independent_complete_readback':item['independent_readback'],
  'training_source_manifest_sha256':item['training_source_manifest_sha256'],
  'N7_used_for_training':False,'N7_private_targets_accessed':False}
assert set(candidates)=={'joint','direct'}
formula=spec['fixed_evaluation_formulas'];raw(formula['path'],16384,formula)
reg={'schema':'ndu.new7.two-frozen-candidate-registration.v1','profile':'ndu.new-joint-direct.seven-row.target-free.v1',
 'original_G_R_complete_admission':spec['original_G_R'],
 'original_N7_G_binding':gr['generation_binding'],'original_N7_R_binding':gr['independent_readback_binding'],
 'original_checkpoint_binding':spec['original_checkpoint_binding'],
 'original_input_model_freeze_identity':gr['model_freeze_identity'],'preparation_plan_identity':gr['preparation_plan_identity'],
 'public_rows':public,'cohort_weights':weights,'per_row_fees':fees,
 'candidates':candidates,'base_identity':'f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66',
 'kernel_identity':'6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666',
 'input_encoder_calls_reused':28,'new_input_encoder_calls':0,'exact_public_files':56,
 'source_dependency_manifest_sha256':'d9c3b7c7071398c870b1cf8c90916287e7274c9b516f395dd1562194d285956c',
 'fixed_evaluation_formulas':formula,
 'primary_across_candidate_metric':'hard external CE under frozen input-only law and original fees',
 'joint_recursive_NDU_reported_separately':True,'Direct_primary_static_mask':15,
 'all16_static_masks_are_diagnostics_not_test_selection':True,
 'G_R_frozen_separately_from_future_scoring_source':True,
 'T_requires_scoring_source_frozen_and_independently_reviewed_before_target_transfer':True,
 'T_requires_actual_complete_new7_G_and_independent_R':True,
 'registration_after_fixed_public_preparation_before_private_target_exposure':True,
 'not_claimed_registered_before_public_covariates':True,'T_access_permitted':False}
protocol={'schema':'ndu.new7.G-R-protocol.v1','cohort_binding':weights,
 'modes':['text','image','audio','video'],'same_28_frozen_raw_unit_F32_pairs':True,
 'joint_per_row':{'static_bundles':16,'paid_bundles':8,'hard_payloads':96,'named_calls':514,
  'temperature':4.0,'new_physical_ticks':128,'actual_policy_from_public_input_only':True},
 'Direct_per_row':{'static_bundles':16,'hard_payloads':64,'named_calls':222,'primary_mask':15,
  'new_actor_kernel_critic_physics_calls':0},
 'shared_public_input_named_per_row':17,'total_named':5271,'total_phases':21,
 'total_bundles':280,'total_payloads':1120,'per_phase_seconds_upper':300,
 'per_phase_raw_bytes_upper':1536<<20,'common_process_address_space_bytes':3<<30,
 'normal_memory_max_bytes':4<<30,'normal_CPU_percent':100,'normal_CPU_threads':1,
 'G_work_seconds_upper':3600,'G_normal_seconds_upper':4200,'G_science_archive_bytes_upper':16<<30,
 'R_work_seconds_upper':3600,'R_normal_seconds_upper':4200,'R_science_archive_bytes_upper':1<<30,
 'control_archive_bytes_upper':64<<20,
 'both_candidates_share_joint_work_ceiling_but_actual_ledgers_differ':True,
 'work_scalars_cover_explicit_residual_drive_critic_arithmetic_not_CPU_instruction_count':True,
 'offline_enumeration_cost_is_not_a_single_deployed_path_cost':True,
 'no_deployment_sampling_implementation_claim':True,'all_limits_are_upper_bounds_not_measured_costs':True,
 'training_encoder_native_C0_target_calls_in_G_R':0,
 'prospective_scoring_formulas':formula,
 'scoring_source_separate_pre_T_freeze_required':True,
 'no_T_or_S_entry_in_G_R_runner':True,'T_access_permitted':False,
 'no_test_training_DP_LP_gradient_reselection_or_target_fitting':True,
 'failed_prefixes_and_normal_jobs_preserved_no_automatic_retry':True}
files={n:b.encode() for n,b in spec['sources'].items()}
assert set(files)=={'new7_common.py','new7_generate.py','new7_readback.py','new7_artifacts.py','run_new7.py'}
files['REGISTRATION.json']=canonical(reg);files['PROTOCOL.json']=canonical(protocol)
ROOT.mkdir(mode=0o700,exist_ok=False)
for n,b in files.items():
 if n.endswith('.py'):ast.parse(b,filename=n)
 write(ROOT/'source'/n,b)
mfnew=write(ROOT/'source/SOURCE_MANIFEST.json',canonical({
 'schema':'ndu.new7.target-free-generation-readback-source.v1','files':{n:pin(b) for n,b in sorted(files.items())}}))
archive=ROOT/'SOURCE.original.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
 for p in sorted((ROOT/'source').iterdir()):z.write(p,p.relative_to(ROOT).as_posix())
with zipfile.ZipFile(archive) as z:
 for n in z.namelist():assert z.read(n)==raw(ROOT/n,1<<20)
result={'schema':'ndu.new7.frozen-source-install.v1','passed':True,'source_manifest':mfnew,
 'registration':{'path':str(ROOT/'source/REGISTRATION.json'),**pin(files['REGISTRATION.json'])},
 'protocol':{'path':str(ROOT/'source/PROTOCOL.json'),**pin(files['PROTOCOL.json'])},
 'source_archive':{'path':str(archive),**pin(raw(archive,2<<20))},
 'files':len(files)+1,'source_dep_sha256':reg['source_dependency_manifest_sha256'],
 'candidate_NPZs':{n:r['npz'] for n,r in candidates.items()},
 'real_available_disk_bytes':shutil.disk_usage(ROOT).free,
 'new_model_encoder_codec_generate_score_target_calls':0,'T_access_permitted':False}
rr=write(ROOT/'SOURCE_INSTALL_RESULT.json',canonical(result))
print(json.dumps({'passed':True,'result':rr,'source_manifest':mfnew,'registration':result['registration'],
 'protocol':result['protocol'],'source_archive':result['source_archive'],'scientific_calls':0,
 'real_available_disk_bytes':result['real_available_disk_bytes']},sort_keys=True,separators=(',',':')))
