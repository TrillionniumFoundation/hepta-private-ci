"""Read-only validation of saved original outputs; no solver or research import."""
from pathlib import Path
import base64
import hashlib
import json

B=Path('/workspace/scratch/0b80cd98f64f/q147_filtered_teacher_box_lp_v1/threads1_continuation_v1')
D=B/'real_execution_v1'
O=D/'downloaded_output'

def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def unwrap(name):
    r=json.loads((D/name).read_bytes());assert not r['isError']
    return json.loads(r['content'][0]['text'])
def write(path,raw):
    with path.open('xb') as f:f.write(raw)
    assert path.read_bytes()==raw

def main():
    root=Path('/home/qian-qi/wsp0b80-q147-filtered-teacher-box-lp-v3/real_once')
    for row in unwrap('REMAINING_SMALL_OUTPUTS_RAW.json')['files']:
        raw=row['text'].encode();assert row['eof'] and pin(raw)==dict(bytes=row['size'],sha256=row['sha256'])
        write(O/Path(row['path']).relative_to(root),raw)
    full_profile=(B/'synthetic_execution/downloaded_output/QUALIFIED_SOLVER_PROFILE.json').read_bytes()
    for name,filename in [('SOLVER_PROFILE_BEFORE.json','PROFILE_BEFORE_INFO.json'),
                          ('SOLVER_PROFILE_AFTER.json','PROFILE_AFTER_INFO.json')]:
        info=unwrap(filename);assert pin(full_profile)==dict(bytes=info['size'],sha256=info['sha256'])
        write(O/'solve'/name,full_profile)
    info=unwrap('SOLVE_OPEN_AUDIT_INFO.json');parts=[];offset=0
    for i in range(4):
        r=unwrap(f'SOLVE_OPEN_AUDIT_{i:03d}_RAW.json');raw=base64.b64decode(r['data_base64'],validate=True)
        assert r['offset']==offset and r['version']==info['version']
        assert r['chunk_sha256']==hashlib.sha256(raw).hexdigest() and r['next_offset']==offset+len(raw)
        offset=r['next_offset'];parts.append(raw)
    assert r['eof'];raw=b''.join(parts);assert pin(raw)==dict(bytes=info['size'],sha256=info['sha256'])
    write(O/'solve/OPEN_AUDIT.json',raw)
    checked=[]
    for phase in ('parent','solve'):
        manifest=json.loads((O/phase/'OUTPUT_MANIFEST.json').read_bytes())
        for row in manifest:
            actual=pin((O/phase/row['name']).read_bytes())
            assert actual=={k:row[k] for k in ('bytes','sha256')}
            checked.append(dict(phase=phase,name=row['name'],**actual))
    parent=json.loads((O/'parent/RESULT.json').read_bytes())
    solve=json.loads((O/'solve/RESULT.json').read_bytes())
    proposal=json.loads((O/'solve/SOLVER_PROPOSAL.json').read_bytes())
    end=json.loads((O/'solve/END.json').read_bytes())
    terminal=unwrap('ORIGINAL_SCIENCE_H_STATUS_01.json');logs=unwrap('ORIGINAL_SCIENCE_H_LOGS_01.json')
    start=unwrap('ORIGINAL_SCIENCE_H_START.json')
    assert terminal['job_id']==logs['job_id']==start['job']['id']=='1a29dbf729e-d253-a46b'
    assert terminal['state']=='succeeded' and terminal['exit_code']==0
    assert terminal['output_complete'] and terminal['output_durable'] and terminal['terminal_publication_confirmed']
    assert not terminal['timed_out'] and not terminal['cancelled']
    for channel in ('stdout','stderr'):
        r=logs[channel];b=bytes.fromhex(r['bytes_hex'])
        assert r['eof'] and r['offset']==0 and r['size']==r['next_offset']==len(b)
        assert r['text'].encode()==b and terminal['log_synced'][channel]
        assert terminal['log_bytes'][channel]['stored']==len(b) and not terminal['log_truncated'][channel]
    assert logs['stderr']['size']==0
    outer=json.loads(logs['stdout']['text'])
    assert parent['complete'] and parent['failure'] is None and parent['all_children_terminal']
    assert parent['released_phases']==['solve'] and parent['children']['solve']['returncode']==0
    assert parent['children']['qualify']['released'] is False and parent['children']['qualify']['returncode']==78
    for phase,child in parent['children'].items():
        for channel,ref in child['logs'].items():
            assert ref['complete'] and pin((O/'parent'/f'{phase}_{channel}.bin').read_bytes())=={k:ref[k] for k in ('bytes','sha256')}
    assert proposal['solver_calls']==1 and proposal['iterations']==60 and proposal['status']==2
    assert not proposal['success'] and not proposal['eligible_for_exact_check']
    assert proposal['point_f64_hex'] is None and proposal['inequality_marginals_f64_hex'] is None
    assert proposal['model_infeasibility_proven'] is False and proposal['actual_producer_checked'] is False
    assert solve['complete'] and solve['solver_calls_started']==solve['solver_calls_completed']==1
    assert solve['actual_head_calls']==solve['world_or_tensor_reads']==0
    assert end['ledger']['phase']=='sole_solver_call_returned'
    assert end['result']=={**pin((O/'solve/RESULT.json').read_bytes()),'path':str(root/'solve/RESULT.json')}
    actual_bytes=sum(p.stat().st_size for p in (O/'solve').iterdir())
    assert actual_bytes==parent['child_output_bytes']['solve']==513907
    assert parent['new_prepare_or_BFS_calls']==parent['new_worlds']==parent['independent_law_reads']==0
    assert parent['prior_solver_attempts_started']==1 and parent['prior_native_iterations_unknown']
    assert parent['reused_preparation']['all_prepared_artifacts_full_bytes_verified']
    result=dict(complete=True,saved_outputs_only=True,new_science=0,original_job_id=terminal['job_id'],
        original_durable_exit=0,all_manifests_verified=checked,
        original_matrix_reused=True,new_prepare_or_BFS=0,new_actual_head=0,
        previous_real_attempts_started=1,new_real_solver_attempts_completed=1,
        solver_status=2,solver_message=proposal['message'],iterations=60,
        original_exact_infeasibility_proof_available=False,serialized_candidate_available=False,
        qualification_released=False,production_admitted=False,
        profile_byte_recovery='whole new-object SHA/size identity with prior fully recovered same bytes',
        complete_logs=True,combined_CPU_after_fsync=outer['combined_CPU_after_fsync'],
        wall_after_fsync=outer['wall_after_fsync'],solve_output_bytes=actual_bytes,
        parent_result=pin((O/'parent/RESULT.json').read_bytes()),proposal=pin((O/'solve/SOLVER_PROPOSAL.json').read_bytes()))
    raw=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
    write(D/'FULL_SAVED_RESULT_AUDIT.json',raw)
    print(json.dumps(dict(complete=True,manifest_members=len(checked),solve_output_bytes=actual_bytes,
        original_solver_status=2,no_mathematical_infeasibility_claim=True,receipt=pin(raw)),sort_keys=True))

if __name__=='__main__':main()
