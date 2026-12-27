"""Build review metadata from fixed local source bytes; never import the candidate."""
from hashlib import sha256
import json
from pathlib import Path

BASE=Path('/workspace/scratch/29c21622cfa1')
ROOT=BASE/'repo_audit_range_generate_group_v3'
SRC=ROOT/'source'
OLD=BASE/'repo_audit_range_generate_recovered_v2'
META=ROOT/'metadata'

def rawpin(raw):
    return {'bytes':len(raw),'sha256':sha256(raw).hexdigest()}
def load(path):
    return json.loads(path.read_bytes())
def put(name,value):
    (SRC/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')

contract=load(OLD/'ENCODER_RECOVERY_CONTRACT.json')
actual=load(BASE/'runtime_hia_dense_group_v4/first_actual_success_v2/ACTUAL_SUCCESS_BINDING.json')
pure=BASE/'runtime_hia_dense_group_v4/pure_profile_v2/frozen_source'
for name,pin in contract['shared_storage_modules'].items():
    assert rawpin((SRC/name).read_bytes())==pin
    assert (SRC/name).read_bytes()==(pure/name).read_bytes()

qualification={
    'published_commit':actual['published_commit'],
    'source_manifest_sha256':actual['source_manifest_sha256'],
    'executor_manifest_sha256':actual['executor_manifest_sha256'],
    'normal_job_id':actual['normal_job_id'],
    'normal_status':{k:actual['originals']['NORMAL_STATUS'][k] for k in ('bytes','sha256')},
    'normal_logs':{k:actual['originals']['NORMAL_LOGS'][k] for k in ('bytes','sha256')},
    'actual_binding':rawpin((BASE/'runtime_hia_dense_group_v4/first_actual_success_v2/ACTUAL_SUCCESS_BINDING.json').read_bytes()),
    'case_count':10,'checks':79,'expected_failed_close_cases':5,
    'qualification_replayed_here':False,
    'admission_route':'Pinned successful encoder already checked complete qualification/normal/two ZIPs; this consumer independently checks its recorded proof, normal full streams and the same five module bytes.'}

put('GROUP_STORAGE_CONTRACT.json',{
    'schema':'natural400.generation-group-storage.v3',
    'pure_profile':'pure_research_group_commit_v4',
    'shared_modules':contract['shared_storage_modules'],
    'actual_qualification':qualification,
    'case_names':contract['storage_case_names'],
    'old_generation_source_manifest_sha256':rawpin((OLD/'SOURCE_MANIFEST.json').read_bytes())['sha256'],
    'capture_return':'Complete frame appended, not necessarily durable. Pending frames cannot justify success or target release.',
    'ordinary_group_max_frames':32,'ordinary_group_max_bytes':8*1024**2,
    'oversized_single_frame_max_bytes':64*1024**2-1,
    'checkpoint_calls_per_store':0,'close_calls_per_store':1,
    'pure_operations':{
      'generation':['fresh_admit_observed','residual_missing','residual_input_forward','residual_q_initial',
        'residual_state_words','residual_root_heads','fresh_visible_geometry','fresh_fixed_decision',
        'fresh_actual_compose','fresh_path_tariff','fresh_video_block','fresh_video_complete','fresh_hard_video_check'],
      'scoring':['fresh_actual_target_decode','fresh_actual_joint_quality','fresh_external_exp','fresh_analytic_H_decision']},
    'operation_scope':'Only these fixed local pure/read-only callbacks; no external side effect is justified by a pending intent. The list is not a proof for arbitrary callbacks.',
    'finalization':'Flush completed captures; record actual ledger; append two final events; close once. A poisoned writer or failed close is never retried.',
    'target_release':'After generation GROUP_CLOSE ACK, expand every original typed capture, read both final events and compare the complete saved cohort and all 192 exported hard payloads to live original bytes. Persist GENERATION_CLOSED; append and flush the scoring public release snapshot; only then authorize exactly 80 private original reads.',
    'failure':'Keep complete, pending and partial tails separately. A physically complete tail without matching group ACK is not durable. Abrupt-process missing counts remain unknown.',
    'new_qualifications':0,'new_scientific_executions':0})

plan=load(OLD/'PLAN_FIXED.json')
plan.update(schema='natural400.ranged-generate-score.plan.v3')
for key in ('workspace','source_root','output','normal_h_idempotency_key'):
    plan[key]=plan[key].replace('-v2','-v3').replace('first_generate_score_v2','first_generate_score_v3')
plan['aggregate_frame_counts']='generation1222+36r; scoring505; total1727+36r, maximum2303; successful-path source expectations only'
plan['storage_profile']='pure_research_group_commit_v4'
plan['ordinary_group_max_frames']=32
plan['ordinary_group_max_bytes']=8*1024**2
plan['actual_final_events']=4
plan['byte_reserve_basis'].update({
    'group_close_metadata_MiB_max':16,'sum_including_group_close_MiB':850,
    'remaining_prefix_margin_MiB':46,
    'scope':'Each frame log has the original raw cap plus one complete frame under64MiB and1MiB event tail. Two GROUP_CLOSE files add at most16MiB; copies of these controls and typed-readback reports consume the unchanged192MiB Output cap. 896MiB prefix/1024MiB archive remain hard final gates; the residual46MiB covers source/outer/failure metadata. This is an engineering reserve, not a proof that every exceptional I/O failure can finalize successfully.'})
plan['storage_timing_scope']='Actual callback wall intervals, layered storage CPU/wall/fsync/readback counts and phase CPU/wall/RSS are retained separately. Nested intervals overlap; no unmeasured old wall time is assigned to model work.'
plan['completion_risks']=[
    'Complete old/new public encoder archive hashing and public source/normal admission remain in the300s work budget.',
    'Output.put and192 exported payload files still use individual fsync/readback; group storage does not remove that cost.',
    'Every generation/scoring typed capture is now expanded before phase acceptance, which costs CPU/I/O even if most content is deduplicated.',
    'Group byte limits, large singleton frames, final full-file scans, device/scheduler delays and outer archive CRC/SHA can dominate wall time.',
    'No runtime or successful completion is asserted; timeout or storage failure preserves the actual prefix and is not automatically resumed.']
put('PLAN_FIXED.json',plan)

numeric=load(OLD/'NUMERIC_WIRING_DELTA.json')
storage_names=set(contract['shared_storage_modules'])-{'n4_fraction.py'}
unchanged=[r for r in numeric['unchanged_original_numeric_members'] if r['name'] not in storage_names]
for row in unchanged:
    assert rawpin((SRC/row['name']).read_bytes())=={k:row[k] for k in ('bytes','sha256')}
assert (SRC/'fresh_generate.py').read_bytes()==(OLD/'fresh_generate.py').read_bytes()
numeric['schema']='natural400.grouped-generator.numeric-and-storage-delta.v3'
numeric['previous_generation_source_commit']='8fc6244e763113d21e8841114b7e8a694e8d6f90'
numeric['previous_generation_source_manifest']=rawpin((OLD/'SOURCE_MANIFEST.json').read_bytes())
numeric['unchanged_original_numeric_members']=unchanged
numeric['fresh_generate_identical_to_generation_v2']=True
numeric['store_generation_scoring_profile']='Four old recording modules are explicitly replaced by the actual pure10 V2 qualified group modules. Fraction helper remains byte-identical. Numerical functions, input/output words, arms, tariffs and ordering remain unchanged.'
numeric['explicit_storage_replacements']={name:{
    'before':rawpin((OLD/name).read_bytes()),'after':rawpin((SRC/name).read_bytes())}
    for name in sorted(storage_names)}
numeric['separate_admission_fix']={
    'member':'range_recovered_prior.py',
    'before':rawpin((OLD/'range_recovered_prior.py').read_bytes()),
    'after':rawpin((SRC/'range_recovered_prior.py').read_bytes()),
    'reason':'The immutable historical FAILED receipt has exactly one expected phase_finalization RuntimeError, while its PROCESS finalization_errors is empty. Admit that exact preserved row, with every existing control/source/job/archive pin unchanged; do not require an empty receipt or accept arbitrary failures.'}
put('NUMERIC_WIRING_DELTA.json',numeric)

protocol=load(OLD/'PROTOCOL.json')
protocol['schema']='natural400.ranged-generate-score.protocol.v3'
protocol['state']='SOURCE_ONLY_NO_V3_EXECUTION'
protocol['scientific_algorithms']['inherited_members']=[r for r in protocol['scientific_algorithms']['inherited_members'] if r['name'] not in storage_names]
protocol['scientific_algorithms']['group_storage_replacements']=numeric['explicit_storage_replacements']
protocol['scientific_algorithms']['unchanged_v2_fresh_generate']=True
protocol['inputs']['qualification']='Actual pure10 V2 passed10/79; its first producer remains FAILED after six saved reports. This role consumes the already admitted actual successful encoder and exact qualification normal/source bytes, never reruns any case.'
protocol['phase_order']=[
    'Admit exact public-only failed-prefix/read-only-audit/successful-recovery controls, fixed historical failed receipt and normal streams; copy64 original observed payloads and64 F32 pairs.',
    'Check the same five actual pure10 V2 group modules and fixed qualification normal identities through the successful encoder; no candidate imports or sources from the failed V2 are changed.',
    'Restore original accepted owner words; execute the unchanged sixteen anchors and three arms in frozen order. Complete request/intent and return graphs append under bounded pure-research groups.',
    'Save all48 complete generations and export all192 original payloads. Flush the actual ledger, append two final events, then close the generation store once.',
    'Read every complete generation typed graph and both events against GROUP_CLOSE; compare the original all-cohort graph and all192 exported bytes. Persist the successful generation-closed proof.',
    'Append and flush the scoring public release snapshot. Only then open exactly16 original private target descriptors plus64 original payloads; preserve complete bytes before semantic assertions.',
    'Execute unchanged64 target decodes,48 exact joint rewards,48 external exponentials and16 purely analytic decisions; no physical rollout or H solve.',
    'Flush actual scoring ledger, append two final events, close once, expand all503 scoring captures and compare both final original values. Preserve complete child/outer prefix, normal evidence and full original ZIP.']
protocol['wrapper_counts']['event_expectation']='4 final events:2 per successful phase; callback intent is now embedded in its original request capture'
protocol['wrapper_counts']['frame_expectation']='1727+36r, maximum2303'
protocol['wrapper_counts']['removed_separate_intent_events']='736+18r; actual callback counts are unchanged'
protocol['wrapper_counts']['group_count_scope']='Actual groups are observed, never filled from expected counts. Count-only illustration ignoring byte cuts:ceil((1220+36r)/32)+19=58..76; this is not a group count guarantee or measured runtime.'
protocol['resources']=plan
protocol['storage_contract']='GROUP_STORAGE_CONTRACT.json'
protocol['success']['required'] += [
    'Exact shared actual pure10 V2 byte identity and matching source/normal admission.',
    'Both single close returns equal actual GROUP_CLOSE files, with complete ACK and no pending/failed frames.',
    'All typed captures expanded; complete call requests/returns/final index/ledger agree, all192 generation bytes exact before private release.',
    'Actual returned, recorded and durable IDs agree only at completed phase boundaries; append return alone is insufficient.']
protocol['previous_failed_generation']={
    'job_id':'1a2b4f9d842-d253-37154','status':'FAILED','preserved':True,
    'source_commit':'8fc6244e763113d21e8841114b7e8a694e8d6f90',
    'source_manifest':rawpin((OLD/'SOURCE_MANIFEST.json').read_bytes()),
    'archive':{'bytes':2267547,'sha256':'8c86f27822b9db372bd67942bfbf9d19c84553df0de05856697f136510f33dd1'},
    'actual_generation':None,'actual_scoring':None,'private_original_open_attempts':0,
    'cause':'Exact historical receipt finalization ABI mismatch; the original failure is not relabelled and is not evidence of a model or time-budget failure.',
    'independent_fix_diff':'metadata/MINIMAL_ADMISSION_FIX.patch'}
put('PROTOCOL.json',protocol)

pub=load(OLD/'ROOT_PUBLICATION_TEMPLATE.json')
pub['schema']='natural400.ranged-generate-score.authorization.v3'
pub['output']=plan['output'];pub['normal_h_idempotency_key']=plan['normal_h_idempotency_key']
put('ROOT_PUBLICATION_TEMPLATE.json',pub)

print(json.dumps({'prepared_metadata':True,'shared_modules':len(contract['shared_storage_modules']),
    'unchanged_original_members':len(unchanged),'new_science':0,'candidate_imports':0}))
