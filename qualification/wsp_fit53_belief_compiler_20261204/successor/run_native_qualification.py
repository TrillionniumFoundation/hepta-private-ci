"""Actual finite-domain native reader and original CI owner artifact roundtrips."""
import gzip
import hashlib
import json
import os
import pathlib
import struct
import subprocess
import sys
import time
import traceback
import zipfile

TASK = pathlib.Path('/home/qian-qi/work/wsp-fit53-b49-20261204-v1/native')
STAGE = TASK / 'reader-stage'
sys.path.insert(0, str(STAGE))
from shadow_mcp import Client, encoded
from owned_cleanup import cleanup_owned

def sha(b):
    return hashlib.sha256(b).hexdigest()

def words(model):
    n = model['network']
    return [v for r in n['w1'] for v in r] + n['b1'] + [v for r in n['w2'] for v in r] + n['b2']

def verify_files(manifest):
    for name, meta in manifest.items():
        b = (STAGE / name).read_bytes()
        assert len(b) == meta['bytes'] and sha(b) == meta['sha256'], name

def main():
    plan_bytes = sys.stdin.buffer.read()
    plan = json.loads(plan_bytes)
    os.umask(0o077)
    output = TASK / 'qualification-v1'
    output.mkdir(mode=0o700, exist_ok=False)
    (output / 'NATIVE_PLAN.json').write_bytes(plan_bytes)
    started = time.perf_counter()
    client = None
    transcript = []
    report = {'schema':'hepta.fit53-b49-native-qualification.v1', 'status':'running',
        'native_plan_sha256':sha(plan_bytes), 'compiler_plan_sha256':plan['compiler_plan_sha256'],
        'original_primary_remains_failed':True, 'production_adoption':False,
        'external_environment_authenticated':False, 'independent_holdout':False,
        'reader_variants':{}, 'owner_roundtrips':{}, 'checks':[]}
    def check(name, ok, **facts):
        report['checks'].append({'name':name, 'passed':bool(ok), **facts})
        if not ok:
            raise AssertionError(name)
    failure = None
    manifest = None
    try:
        build = json.loads((STAGE / 'BUILD_RESULT.json').read_bytes())
        assert build['exit_code'] == 0
        reader = pathlib.Path(build['binary_path'])
        runtime = TASK / 'hepta-runtime'
        check('reader_binary_sha', sha(reader.read_bytes()) == plan['reader_binary_sha256'])
        check('ci_owner_binary_sha', sha(runtime.read_bytes()) == plan['runtime_binary_sha256'])
        manifest = json.loads((STAGE / 'PACKET_MANIFEST.json').read_bytes())
        check('staged_packet_manifest_sha', sha((STAGE / 'PACKET_MANIFEST.json').read_bytes())
              == plan['packet_manifest_sha256'])
        verify_files(manifest)
        original = (STAGE / 'inputs/BASELINE_MODEL.json').read_bytes()
        candidate = (STAGE / 'inputs/CANDIDATE_MODEL.json').read_bytes()
        wrong = (STAGE / 'inputs/NEGATED_HEAD_MODEL.json').read_bytes()
        source = (STAGE / 'inputs/base.safetensors').read_bytes()
        check('bound_candidate_sha', sha(candidate) == plan['candidate_sha256'])
        check('bound_negated_control_sha', sha(wrong) == plan['negated_sha256'])
        targets = json.loads((STAGE / 'inputs/FIXED_TARGETS.json').read_bytes())
        worlds = []
        for wid in ['0000', '0032']:
            public = (STAGE / f'inputs/world_{wid}_PUBLIC.json').read_bytes()
            worlds.append({'public_json':public.decode(), 'expected_public_sha256':sha(public)})
            check(f'public_identity_{wid}', sha(public) == targets[wid]['public_sha256'])
        old_model = json.loads(original)
        before = words(old_model)
        editable = set(range(4272, 4320)) | {4323}
        changed = []
        for i, (a, b) in enumerate(zip(before, words(json.loads(candidate)))):
            if struct.pack('<d', a) != struct.pack('<d', b):
                changed.append(i)
        check('only_49_word_domain_changed', set(changed) <= editable and bool(changed),
              changed_words=len(changed), changed_word_indices=changed, protected_words=4275)
        check('candidate_keeps_85_48_body_and_Q_heads', all(i >= 4272 and i != 4320
              and i != 4321 and i != 4322 for i in changed))
        report['changed_word_indices'] = changed
        report['protected_words'] = 4275
        for name, model_bytes in [('candidate', candidate), ('no_op', original), ('negated', wrong)]:
            request = {'original_json':original.decode(), 'expected_original_sha256':sha(original),
                'candidate_json':model_bytes.decode(), 'expected_candidate_sha256':sha(model_bytes),
                'worlds':worlds}
            raw = encoded(request)
            (output / f'reader-{name}.request.json').write_bytes(raw)
            run_start = time.perf_counter()
            run = subprocess.run([str(reader)], input=raw, capture_output=True, timeout=40)
            elapsed = time.perf_counter() - run_start
            (output / f'reader-{name}.response.json').write_bytes(run.stdout)
            (output / f'reader-{name}.stderr').write_bytes(run.stderr)
            check(f'reader_{name}_exit', run.returncode == 0, exit_code=run.returncode)
            check(f'reader_{name}_output_budget', len(run.stdout) <= 8 * 1024 * 1024)
            result = json.loads(run.stdout)
            check(f'reader_{name}_input_binding', result['original_sha256'] == sha(original)
                  and result['candidate_sha256'] == sha(model_bytes))
            mismatches = 0
            changed_actions = 0
            counts = []
            per_world = []
            for wid, world_result in zip(['0000', '0032'], result['worlds']):
                expected = targets[wid]['rows']
                actual = world_result['rows']
                check(f'reader_{name}_{wid}_coverage', len(actual) == len(expected), count=len(actual))
                counts.append(len(actual))
                for a, e in zip(actual, expected):
                    assert a['native_state_index'] == e['native_state_index']
                    assert a['state_key_hex'] == e['state_key_hex'] and a['state_sha256'] == e['state_sha256']
                    assert a['legal'] == e['legal']
                    assert a['baseline_action'] == e['baseline_action']
                    assert a['baseline_scores_f64_le_hex'] == e['baseline_scores_f64_le_hex']
                    assert a['verifier_endpoint_f64_le_hex'] == e['verifier_endpoint_f64_le_hex']
                    wanted_edges = [{k:r[k] for k in ['action','next_native_state_index',
                        'normalized_probability_f64_le_hex','fee_f64_le_hex']} for r in e['branches']]
                    assert a['branches'] == wanted_edges
                    # STOP and all three unchanged continuation score words are exact.
                    assert a['candidate_scores_f64_le_hex'][:64] == a['baseline_scores_f64_le_hex'][:64]
                    mismatches += a['candidate_action'] != e['candidate_action']
                    changed_actions += a['candidate_action'] != e['baseline_action']
                    if name == 'no_op':
                        assert a['candidate_scores_f64_le_hex'] == a['baseline_scores_f64_le_hex']
                quality = world_result['quality']
                check(f'reader_{name}_{wid}_complete_DP', quality['complete_requested_cohort_evaluated']
                      and quality['states_enumerated'] == len(expected))
                per_world.append(quality)
                if name == 'no_op':
                    wq = quality['worlds'][0]
                    check(f'noop_{wid}_zero_policy_delta', wq['root_gross_gain'] == {'lo':0.,'hi':0.}
                          and wq['all_state_gross_noninferiority'] and wq['changed_actions'] == 0)
            if name == 'candidate':
                check('candidate_all_792_target_actions', mismatches == 0, mismatches=mismatches)
                check('candidate_native_complete_DP_qualified', result['cohort_quality']['accepted']
                      and result['cohort_quality']['states_enumerated'] == 792)
            elif name == 'no_op':
                check('no_op_all_792_actions_unchanged', changed_actions == 0)
            else:
                check('fixed_negation_rejects_target_equivalence', mismatches > 0, mismatches=mismatches)
            report['reader_variants'][name] = {'request_sha256':sha(raw),
                'response_sha256':sha(run.stdout), 'response_bytes':len(run.stdout),
                'elapsed_seconds':elapsed, 'native_report_seconds':result['wall_seconds'],
                'state_counts':counts, 'target_action_mismatches':mismatches,
                'changed_actions':changed_actions, 'world_qualities':per_world,
                'cohort_quality':result['cohort_quality']}
        # Full original CI owner, fresh policy and private state. No deployed policy is read.
        state = output / 'state'; fixtures = output / 'fixtures'
        state.mkdir(mode=0o700); fixtures.mkdir(mode=0o700)
        source_path = fixtures / 'base.safetensors'
        source_path.write_bytes(source); source_path.chmod(0o600)
        policy = output / 'runtime.json'
        policy_value = {'state_dir':str(state), 'controller_workspace_roots':[str(fixtures)],
            'hosts':{'disabled_fixture':{'ssh_target':'never-connect.invalid','platform':'linux',
                'remote_state_dir':str(output / 'never-launch'),'allow_execute':False,
                'allow_pty':False,'allow_write':False,'allow_job_network':False,
                'allow_detached_fallback':False}},'weight_workers':{}}
        policy.write_bytes(encoded(policy_value)); policy.chmod(0o600)
        report['isolated_policy_sha256'] = sha(policy.read_bytes())
        client = Client(runtime, policy, fixtures, output, 1, transcript)
        listing = client.rpc('tools/list', {})
        names = {tool['name'] for tool in listing['result']['tools']}
        check('original_CI_owner_tool_advertised', 'weight_policy_semantic_roundtrip' in names)
        report['advertised_tool_count'] = len(names)
        def arguments(model_bytes):
            return {'operation':'roundtrip',
                'profile':'hepta.joint-renewal.normalized-policy-delta-guard.v1',
                'expected_implementation_sha256':plan['owner_implementation_sha256'],
                'path':str(source_path), 'expected_sha256':sha(source),
                'checkpoint_json':original.decode(), 'expected_checkpoint_sha256':sha(original),
                'candidate_checkpoint_json':model_bytes.decode(),
                'expected_candidate_checkpoint_sha256':sha(model_bytes), 'worlds':worlds,
                'maximum_update_l2_norm':128., 'declared_edit_cost':0., 'minimum_net_gain':0.}
        for name, model_bytes in [('candidate', candidate), ('negated', wrong)]:
            run_start = time.perf_counter()
            receipt = client.call('weight_policy_semantic_roundtrip', arguments(model_bytes))
            (output / f'owner-{name}.json').write_bytes(encoded(receipt))
            check(f'owner_{name}_restored_original', receipt['restored_original_bytes'])
            restored_path = pathlib.Path(receipt['restoration']['artifact_path']).resolve(strict=True)
            candidate_path = pathlib.Path(receipt['candidate']['artifact_path']).resolve(strict=True)
            assert restored_path.is_relative_to(state.resolve()) and candidate_path.is_relative_to(state.resolve())
            check(f'owner_{name}_full_inverse_bytes', restored_path.read_bytes() == source)
            payload = struct.pack('<4324d', *words(json.loads(model_bytes)))
            expected_artifact = source[:-len(payload)] + payload
            check(f'owner_{name}_candidate_payload_exact', candidate_path.read_bytes() == expected_artifact)
            check(f'owner_{name}_source_unchanged', source_path.read_bytes() == source)
            if name == 'candidate':
                check('original_CI_weight_edit_quality_pass', receipt['accepted']
                      and receipt['quality']['states_enumerated'] == 792
                      and receipt['derived_patch']['changed_words'] == len(changed))
            report['owner_roundtrips'][name] = {'accepted':receipt['accepted'],
                'quality':receipt['quality'], 'candidate':receipt['candidate'],
                'restoration':receipt['restoration'], 'restored_original_bytes':True,
                'response_sha256':sha(encoded(receipt)), 'elapsed_seconds':time.perf_counter()-run_start,
                'server_wall_seconds':receipt['wall_seconds']}
        refusal = client.call('weight_policy_semantic_roundtrip', arguments(original), expect_error=True)
        check('no_op_owner_explicit_empty_edit_refusal', 'no changed parameter words' in json.dumps(refusal))
        client.close()
        report['owned_runtime_reaped_exit_code'] = client.process.returncode
        check('owned_runtime_EOF_exit_zero', client.process.returncode == 0)
        check('original_source_still_exact', source_path.read_bytes() == source)
        report['status'] = 'passed'
    except BaseException as error:
        failure = error
        report['status'] = 'failed'
        report['primary_failure'] = f'{type(error).__name__}: {error}'
        report['traceback'] = traceback.format_exc()
    finally:
        if client is not None and client.process.poll() is None:
            report['owned_cleanup'] = cleanup_owned(client)
        try:
            if manifest is not None:
                verify_files(manifest)
            assert sha((TASK / 'hepta-runtime').read_bytes()) == plan['runtime_binary_sha256']
            report['input_source_and_runtime_bytes_unchanged'] = True
        except BaseException as error:
            report['final_identity_error'] = f'{type(error).__name__}: {error}'
            report['status'] = 'failed'
            if failure is None:
                failure = error
        report['total_seconds'] = time.perf_counter() - started
        (output / 'RPC_TRANSCRIPT.json').write_bytes(encoded(transcript))
        report['rpc_transcript_sha256'] = sha((output / 'RPC_TRANSCRIPT.json').read_bytes())
        (output / 'RESULT.json').write_bytes((json.dumps(report,indent=2,sort_keys=True)+'\n').encode())
        archive = TASK / 'native-qualification-evidence.zip'
        with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for p in sorted(output.iterdir()):
                if p.is_file():
                    z.write(p, p.name)
            for name in ['BUILD_RESULT.json','PACKET_MANIFEST.json','reader/Cargo.lock','build.stderr']:
                z.write(STAGE / name, 'build/' + name.replace('reader/', ''))
        summary = {'status':report['status'],'result_sha256':sha((output/'RESULT.json').read_bytes()),
            'evidence_zip_sha256':sha(archive.read_bytes()),'evidence_zip_bytes':archive.stat().st_size,
            'total_seconds':report['total_seconds'],'checks':len(report['checks']),
            'primary_failure':report.get('primary_failure')}
        print(json.dumps(summary,indent=2,sort_keys=True))
    if failure is not None:
        raise failure

if __name__ == '__main__':
    main()
