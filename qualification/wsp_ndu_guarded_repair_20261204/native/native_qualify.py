"""Fixed full-checkpoint native Q147 evaluation and original owner restoration."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
import traceback

from mcp_transport import Client, encoded


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def model_words(raw):
    n = json.loads(raw)['network']
    v = [x for row in n['w1'] for x in row] + n['b1'] + [x for row in n['w2'] for x in row] + n['b2']
    assert len(v) == 4324
    return struct.pack('<4324d', *v)


def pinned(pin):
    p = Path(pin['path'])
    before = p.stat()
    raw = p.read_bytes()
    after = p.stat()
    assert (before.st_ino,before.st_mtime_ns,before.st_size) == (after.st_ino,after.st_mtime_ns,after.st_size)
    assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256']
    return raw


def main():
    root = Path(sys.argv[1])
    raw_plan = (root/'NATIVE_PLAN.json').read_bytes()
    assert sha(raw_plan) == sys.argv[2]
    plan = json.loads(raw_plan)
    for name, digest in plan['sources'].items():
        assert sha((root/name).read_bytes()) == digest
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    output = root/'output'
    output.mkdir(mode=0o700)
    report = {'schema':'hepta.fit53-q147-native-qualification.v1','status':'running',
              'native_plan_sha256':sha(raw_plan), 'reader_results':{},
              'active_pointer_changed':False, 'declared_edit_cost':0,
              'full_Q32_NDU_claimed':False, 'independent_holdout':False,
              'no_retuning_or_guard_change':True, 'checks':[]}
    def check(name, ok):
        report['checks'].append({'name':name,'passed':bool(ok)})
        assert ok, name
    start = time.monotonic()
    client = None
    transcript = []
    inputs = {}
    try:
        inputs = {name:pinned(pin) for name,pin in plan['inputs'].items()}
        original, belief, candidate = inputs['original'],inputs['belief'],inputs['candidate']
        target = json.loads(inputs['targets'])
        old_words, belief_words, new_words = [model_words(raw) for raw in (original,belief,candidate)]
        old = struct.unpack('<4324Q',old_words)
        mid = struct.unpack('<4324Q',belief_words)
        new = struct.unpack('<4324Q',new_words)
        q_domain = set(range(4128,4272)) | {4320,4321,4322}
        q_changed = [i for i,(a,b) in enumerate(zip(mid,new)) if a!=b]
        total_changed = [i for i,(a,b) in enumerate(zip(old,new)) if a!=b]
        check('Q_only_changes_from_accepted_Belief', set(q_changed)<=q_domain and len(q_changed)==plan['changed_q_words'])
        check('combined_changed_word_count', len(total_changed)==plan['combined_changed_words'])
        report['changed_q_word_indices'] = q_changed
        report['combined_changed_word_indices'] = total_changed
        worlds = [{'public_json':inputs['public_'+wid].decode(),
                   'expected_public_sha256':sha(inputs['public_'+wid])} for wid in ('0000','0032')]
        for label, base in [('original',original),('accepted_belief',belief)]:
            request = {'original_json':base.decode(),'expected_original_sha256':sha(base),
                       'candidate_json':candidate.decode(),'expected_candidate_sha256':sha(candidate),
                       'worlds':worlds}
            raw = encoded(request)
            (output/f'reader-{label}.request.json').write_bytes(raw)
            before = time.monotonic()
            run = subprocess.run([plan['inputs']['reader']['path']],input=raw,capture_output=True,timeout=45)
            elapsed = time.monotonic()-before
            (output/f'reader-{label}.response.json').write_bytes(run.stdout)
            (output/f'reader-{label}.stderr').write_bytes(run.stderr)
            check(f'{label}_reader_exit',run.returncode==0)
            check(f'{label}_reader_output_bound',len(run.stdout)<=8*1024*1024)
            result = json.loads(run.stdout)
            check(f'{label}_input_hashes',result['original_sha256']==sha(base) and result['candidate_sha256']==sha(candidate))
            check(f'{label}_source_identity',result['source_identity']==plan['reader_source_identity'])
            mismatch, state_counts = 0, []
            check(f'{label}_world_count',len(result['worlds'])==len(target)==2)
            for wi, (world, expected) in enumerate(zip(result['worlds'],target)):
                check(f'{label}_{wi}_public',world['public_sha256']==expected['public_sha256'])
                rows = world['rows']
                check(f'{label}_{wi}_coverage',len(rows)==len(expected['rows'])==(442 if wi==0 else 350))
                state_counts.append(len(rows))
                for row,(index,state_sha,action) in zip(rows,expected['rows']):
                    assert row['native_state_index']==index and row['state_sha256']==state_sha
                    assert row['candidate_action'] in range(6) and row['legal'][row['candidate_action']]
                    mismatch += row['candidate_action'] != action
                    if label=='accepted_belief':
                        # STOP/PUT/CALL bytes cannot change when only Q heads change.
                        a=bytes.fromhex(row['candidate_scores_f64_le_hex'])
                        b=bytes.fromhex(row['baseline_scores_f64_le_hex'])
                        assert a[:8]==b[:8] and a[32:]==b[32:]
            check(f'{label}_complete_cohort',result['cohort_quality']['states_enumerated']==792
                  and result['cohort_quality']['complete_requested_cohort_evaluated'])
            report['reader_results'][label] = {'target_mismatches':mismatch,'state_counts':state_counts,
                'cohort_quality':result['cohort_quality'],'response_sha256':sha(run.stdout),
                'elapsed_seconds':elapsed,'native_wall_seconds':result['wall_seconds']}
        state,fixtures=output/'state',output/'fixtures'
        state.mkdir(mode=0o700)
        fixtures.mkdir(mode=0o700)
        source=fixtures/'base.safetensors'
        source.write_bytes(inputs['artifact'])
        source.chmod(0o600)
        policy=output/'runtime.json'
        policy.write_bytes(encoded({'state_dir':str(state),'controller_workspace_roots':[str(fixtures)],
            'hosts':{'disabled_fixture':{'ssh_target':'never-connect.invalid','platform':'linux',
                'remote_state_dir':str(output/'never-launch'),'allow_execute':False,'allow_pty':False,
                'allow_write':False,'allow_job_network':False,'allow_detached_fallback':False}},'weight_workers':{}}))
        policy.chmod(0o600)
        client=Client(Path(plan['inputs']['runtime']['path']),policy,fixtures,output,1,transcript)
        names={t['name'] for t in client.rpc('tools/list',{})['result']['tools']}
        check('original_owner_available','weight_policy_semantic_roundtrip' in names)
        before=time.monotonic()
        receipt=client.call('weight_policy_semantic_roundtrip',{
            'operation':'roundtrip','profile':'hepta.joint-renewal.normalized-policy-delta-guard.v1',
            'expected_implementation_sha256':plan['owner_implementation_sha256'],
            'path':str(source),'expected_sha256':sha(inputs['artifact']),
            'checkpoint_json':original.decode(),'expected_checkpoint_sha256':sha(original),
            'candidate_checkpoint_json':candidate.decode(),'expected_candidate_checkpoint_sha256':sha(candidate),
            'worlds':worlds,'maximum_update_l2_norm':128.,'declared_edit_cost':0.,'minimum_net_gain':0.})
        (output/'OWNER_RECEIPT.json').write_bytes(encoded(receipt))
        restored=Path(receipt['restoration']['artifact_path']).resolve(strict=True)
        patched=Path(receipt['candidate']['artifact_path']).resolve(strict=True)
        check('owner_paths_scoped',restored.is_relative_to(state.resolve()) and patched.is_relative_to(state.resolve()))
        check('owner_reported_restore',receipt['restored_original_bytes'])
        check('full_original_byte_restore',restored.read_bytes()==inputs['artifact'])
        check('candidate_payload_exact',patched.read_bytes()==inputs['artifact'][:-len(new_words)]+new_words)
        check('source_artifact_unchanged',source.read_bytes()==inputs['artifact'])
        check('owner_count_matches_words',receipt['derived_patch']['changed_words']==len(total_changed))
        report['owner']={'accepted':receipt['accepted'],'quality':receipt['quality'],
                         'restored_original_bytes':True,'elapsed_seconds':time.monotonic()-before,
                         'native_wall_seconds':receipt['wall_seconds'],'response_sha256':sha(encoded(receipt))}
        client.close()
        report['owned_runtime_exit_code']=client.process.returncode
        check('owned_runtime_closed_normally',client.process.returncode==0)
        for name,pin in plan['inputs'].items():
            check('unchanged_'+name,pinned(pin)==inputs[name])
        report['all_target_actions_match']=all(v['target_mismatches']==0 for v in report['reader_results'].values())
        report['native_quality_qualified']=report['all_target_actions_match'] and receipt['accepted']
        report['B49_retention_qualified']=report['reader_results']['accepted_belief']['cohort_quality']['all_state_gross_noninferiority']
        report['status']='execution_completed'
    except BaseException as error:
        report.update({'status':'execution_failed','error':repr(error),'traceback':traceback.format_exc()})
    finally:
        if client is not None and client.process.poll() is None:
            try:
                client.close()
            except BaseException as error:
                report['close_failure']=repr(error)
                report['status']='execution_failed'
        (output/'TRANSCRIPT.json').write_bytes(encoded(transcript))
        report['wall_seconds']=time.monotonic()-start
        raw=encoded(report)
        (output/'RESULT.json').write_bytes(raw)
        print(json.dumps({'status':report['status'],'native_quality_qualified':report.get('native_quality_qualified'),
                          'B49_retention_qualified':report.get('B49_retention_qualified'),
                          'target_actions_match':report.get('all_target_actions_match'),
                          'result_sha256':sha(raw),'wall_seconds':report['wall_seconds'],
                          'error':report.get('error')}))
    if report['status']=='execution_failed':
        raise SystemExit(2)


if __name__=='__main__':
    main()
