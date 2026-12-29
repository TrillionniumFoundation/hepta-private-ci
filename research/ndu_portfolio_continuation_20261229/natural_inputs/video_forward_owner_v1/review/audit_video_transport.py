"""Read-only transport metadata audit; no model or native execution."""
from pathlib import Path
import hashlib
import json
import zlib

ROOT=Path(__file__).resolve().parent
records=json.loads((ROOT/'SOURCE_RECORDS.json').read_bytes())
checks=[]
def ident(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def check(name,value):
    checks.append(dict(check=name,passed=bool(value)))
    if not value:
        raise AssertionError(name)
def load(name):
    b=(ROOT/name).read_bytes()
    if name in records:
        check(name+':identity',ident(b)=={k:records[name][k] for k in ('bytes','sha256')})
    return json.loads(b)

q=load('QUALIFICATION.json');run=load('RUN_RECEIPT.json');artifact=load('ARTIFACT_REVIEW.json')
supervision=load('SUPERVISOR_RECEIPT.json');memory=load('TREE_MEMORY_GATE.json')
manifest=load('video_forward_artifact_manifest.json');final=load('FINAL_EXECUTION_RECEIPT.json')
archive=load('ARCHIVE_READBACK_V1.json');inputs=load('PRIVATE_INPUT_IDENTITY_READBACK_V1.json')
public=load('PUBLIC_FILES_READBACK.json');status=load('H_AUTHORITATIVE_STATUS_READBACK.json')['status']
packet_path=Path('/tmp/ndu-ca8ebade3ce1-general/video_forward_transport_v2/TRANSPORT_PACKET.json.zlib')
b=packet_path.read_bytes()
check('frozen_packet',ident(b)==dict(bytes=95189,sha256='9b59ec16d3f2641530d90723f48f147cbdc3bb564b5c5a49dee129bb121882fe'))
packet=json.loads(zlib.decompress(b))
sources={n:r['identity'] for n,r in packet['sources'].items()}
check('source_count_from_manifest',len(sources)==artifact['source_count']==final['source_count'])
check('all_source_before_and_after',run['source_before']==sources and run['sources_unchanged'])
for n,r in sources.items():
    check('public_source:'+n,public['sources/'+n]==r)
check('all_input_before_and_after',run['input_before']==packet['private_inputs'] and run['inputs_unchanged'])
check('15_independent_input_hashes',inputs['input_count']==artifact['input_count']==15 and inputs['input_bytes']==1605515 and inputs['all_exact'])
for n,r in packet['private_inputs'].items():
    got=inputs['records'][n]
    check('original_and_staged:'+n,got['group']==r['group'] and got['original']==got['actual_staged']==r['identity'])
check('run_freeze',run['run_freeze']==packet['run_freeze_identity'])
check('one_scientific_launch',run['scientific_launch_count']==artifact['scientific_executions']==final['scientific_launch_count']==1)
check('authoritative_H_success',status['job_id']==artifact['job_id']==final['job_id']=='1a2c2aad2e0-49c7-1810f'
      and status['state']==final['state']=='succeeded' and status['exit_code']==final['exit_code']==0
      and not status['timed_out'] and not status['cancelled'] and status['output_durable'])
check('ROG_not_claimed_cloud_rejection',final['provider']=='rog' and final['colab_readiness_cancelled_not_admission_rejected'])
check('supervisor_receipt',run['supervision']==supervision)
check('ECHILD_before_artifact_IO',supervision['passed'] and supervision['subreaper_readback']
      and supervision['complete_tree_quiescent'] and supervision['cleanup']['complete']
      and supervision['cleanup']['killed_pids']==[] and supervision['adopted_descendants']==[]
      and not supervision['leader_left_descendants'] and run['process_tree_quiescent_before_artifact_io'])
check('240s_scientific_boundary',run['scientific_exit_code']==supervision['scientific_exit_code']==0
      and run['scientific_deadline_seconds']==supervision['scientific_deadline_seconds']==240
      and not run['scientific_timeout'] and 0<run['scientific_seconds']<240 and run['scientific_passed'])
check('three_distinct_actual_PIDs',len({supervision['scientific_leader_pid'],q['crash_exit']['pid'],q['resume']['pid']})==3
      and supervision['all_reaped']==[dict(pid=supervision['scientific_leader_pid'],returncode=0)])
check('actual_cgroup_2GiB_2CPU',memory==run['whole_tree_memory_enforcement']==final['whole_tree_memory_enforcement']
      and memory['memory_max_bytes']==2147483648 and memory['driver_present_in_cgroup']
      and memory['cpu_max']=='200000 100000' and final['job_id'] in memory['membership'])
check('AS_is_separate',run['inherited_per_process_rlimit_as']==supervision['per_process_rlimit_as']==[2147483648,2147483648]
      and run['affinity']==supervision['affinity']==[0,1])
check('duration_scopes',final['record_duration_is_not_scientific_duration']
      and final['scientific_seconds']==run['scientific_seconds']==supervision['scientific_seconds']
      and final['driver_through_artifact_seconds']==manifest['total_transport_seconds']
      and final['job_record_creation_to_terminal_seconds']>final['driver_through_artifact_seconds']>final['scientific_seconds'])
check('no_native_training_quality_claim',run['native_ndu_invocations']==run['training_updates']==0 and not final['model_quality_claim'])
check('archive_originals_and_extracted_bytes_equal',public==artifact['public_members']==archive['groups']['video_forward_public']['public_members']
      and archive['groups']['video_forward_public']['extracted_equal'])
fixed={'RUN_RECEIPT.json','SUPERVISOR_COMMAND.json','SUPERVISOR_RECEIPT.json','TREE_MEMORY_GATE.json',
       'logs/qualify.stdout.log','logs/qualify.stderr.log','logs/supervisor.stdout.log','logs/supervisor.stderr.log'}
allowed=fixed|{'sources/'+n for n in sources}|{'results/'+n for n in packet['public_result_paths']}
check('strict_public_whitelist',set(public)<=allowed and fixed<=set(public)
      and all('sources/'+n in public for n in sources)
      and not any(Path(n).suffix in ('.pt','.sqlite','.npz','.u8','.s16le') for n in public))
check('successful_path_has_no_failure_artifacts',not any('FAILED.json' in n or 'PARTIAL_UNINTERRUPTED.json' in n for n in public))
subrecords={'results/private_state_fixtures/crash_child/COMMITTED_EXIT.json':q['crash_exit'],
            'results/private_state_fixtures/resume_child/QUALIFICATION.json':q['resume'],
            'results/private_state_fixtures/CRASH_PROCESS_RECEIPT.json':q['crash_process'],
            'results/private_state_fixtures/RESUME_PROCESS_RECEIPT.json':q['resume_process']}
for n,v in subrecords.items():
    check('embedded_child_original:'+n,ident((json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode())==public[n])
check('all_stderr_empty',all(public[n]['bytes']==0 for n in public if n.endswith('stderr.log')))
check('no_private_extraction',not artifact['private_archives_extracted'] and not archive['private_archives_extracted'])
check('all_private_files_accounted',archive['groups']['video_forward_private_tensors']['members']==7
      and archive['groups']['video_forward_private_state']['members']==8 and run['unlisted_result_files_retained_privately']==15)
for g in manifest['groups']:
    n=g['group'];a=archive['groups'][n];r=artifact['archives'][n];original=g['original_private_archive']
    check(n+':exact_bytes_CRC_visibility',a['bytes']==r['bytes']==original['bytes'] and
          a['sha256']==r['sha256']==original['sha256'] and a['visibility']==r['visibility']==g['visibility'] and a['crc_passed'])
    check(n+':single_artifact',len(g['parts'])==1 and g['parts'][0]==original and original['bytes']<=4194304)
    if g['visibility']=='private':
        check(n+':no_overlap_or_export',not a['public_result_member_overlap'] and not a['unpacked_private_bytes'])
check('aggregate_artifact_cap',manifest['all_artifact_bytes']==sum(g['original_private_archive']['bytes'] for g in manifest['groups'])
      and manifest['all_artifact_bytes']<=96*1024*1024 and manifest['passed'] and not manifest['scientific_reexecution_on_packaging_failure'])
science=load('SCIENCE_REVIEW_V1.json')
check('science_328_checks',science['passed'] and len(science['checks'])==science['check_count']==328 and all(c['passed'] for c in science['checks']))
report=dict(schema='hepta.video-forward-independent-complete-review.v1',passed=True,
    transport_check_count=len(checks),scientific_check_count=science['check_count'],checks=checks,
    total_checks=len(checks)+science['check_count'],evidence=records,
    science_review=ident((ROOT/'SCIENCE_REVIEW_V1.json').read_bytes()),auditor=ident(Path(__file__).read_bytes()),
    original_three_reference=q['original_three_reference'],original_video_reference=q['original_video_reference'],
    independent_costs=science['independent_costs'],actual_all_forward_cost=q['measured_full_experiment_forwards'],
    source_count=len(sources),private_input_count=len(packet['private_inputs']),public_member_count=len(public),
    resources=dict(actual_cgroup=memory,main_environment=q['environment'],resume_environment=q['resume']['environment']),
    scientific_seconds=final['scientific_seconds'],driver_seconds=final['driver_through_artifact_seconds'],
    expected_crash_exit=62,crash_pid=q['crash_exit']['pid'],resume_pid=q['resume']['pid'],
    new_model_native_training=False,private_media_exported=False,
    limits=['Four independent requests, not one cross-modal semantic context or a foundation-model training result.',
            'Logical new Tensor bytes, dense Linear MACs, root calls and sequence events are the declared cost axes; they are not total hardware FLOPs or serialized/disk bytes.',
            'Successful source-equivalent execution and recovery do not change historical quality rankings or the speech negative results.',
            'Independent per-member durable restoration is not an atomic joint-controller transaction.',
            'Local outbox reread/ack does not establish external exactly-once delivery.',
            'No four-modal NDU solver is executed; finite-horizon capacity remains a separate contract.',
            'No failure partial JSON is expected on this successful path. Exact crash and fresh-child original records are checked against their embedded final reports.'])
b=(json.dumps(report,indent=2,sort_keys=True)+'\n').encode();out=ROOT/'INDEPENDENT_REVIEW_V1.json'
if out.exists():
    assert out.read_bytes()==b
else:
    out.write_bytes(b)
print(json.dumps(dict(path=str(out),bytes=len(b),sha256=ident(b)['sha256'],passed=True,total_checks=report['total_checks'])))
