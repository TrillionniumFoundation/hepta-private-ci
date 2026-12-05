"""Real native NDU owner calls; frozen controls, no fitting or new schedules."""
from pathlib import Path
import gzip
import hashlib
import json
import os
import re
import shutil
import struct
import sys
import time
import traceback

from mcp_transport import Client, encoded
from owned_cleanup import cleanup_owned

TOOL = 'weight_policy_semantic_roundtrip'
PROFILE = 'hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1'
PACKET_SHA = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
TRAINED_SHA = '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, expected, limit):
    before = path.stat()
    assert path.is_file() and not path.is_symlink() and before.st_nlink == 1
    assert before.st_size <= limit
    raw = path.read_bytes()
    after = path.stat()
    identity = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    assert identity(before) == identity(after) and sha(raw) == expected, str(path)
    return raw


def words(raw):
    n = json.loads(raw)['network']
    values = [x for row in n['w1'] for x in row] + n['b1'] + [x for row in n['w2'] for x in row] + n['b2']
    assert len(values) == 4324
    return struct.pack('<4324d', *values)


def overlay(raw):
    body = words(raw)
    header = encoded({'__metadata__': {'schema': 'hepta.fit53.lossless-network-overlay.v1',
        'original_checkpoint_json': raw.decode(), 'original_checkpoint_sha256': sha(raw)},
        'network.f64': {'dtype': 'F64', 'shape': [4324], 'data_offsets': [0, len(body)]}})
    header += b' ' * ((-len(header)) % 8)
    return struct.pack('<Q', len(header)) + header + body


def owner_files(state):
    result = {}
    for name in ['weight-artifacts-v1', 'weight-guard-journal-v1']:
        root = state / name
        if root.exists():
            for path in sorted(root.rglob('*')):
                if path.is_file():
                    assert not path.is_symlink()
                    result[str(path.relative_to(state))] = sha(path.read_bytes())
    return result


def implementation(source):
    text = (source / 'src/mcp/weight_policy.rs').read_text()
    block = text.split('const SOURCES:', 1)[1].split('\n];', 1)[0]
    names = re.findall(r'"((?:src/|qualification/)[^"]+|Cargo\.lock)"', block)
    assert len(names) == len(set(names)) == 27
    digest = hashlib.sha256(b'hepta.policy-delta-guard-source.v1\0')
    for name in names:
        raw = (source / name).read_bytes()
        label = name.encode()
        digest.update(struct.pack('<Q', len(label)) + label + struct.pack('<Q', len(raw)) + raw)
    return digest.hexdigest()


def main():
    os.umask(0o077)
    task = Path(sys.argv[1])
    plan_raw = (task / 'STDIO_PLAN.json').read_bytes()
    assert len(sys.argv) == 3 and sha(plan_raw) == sys.argv[2]
    plan = json.loads(plan_raw)
    output = task / 'stdio'
    output.mkdir(mode=0o700, exist_ok=False)
    transcript, client = [], None
    report = {'schema': 'hepta.fit53-reference-ndu-owner-stdio.v1', 'status': 'RUNNING',
        'plan_sha256': sha(plan_raw), 'binary_sha256': plan['binary_sha256'],
        'implementation_sha256': plan['implementation_sha256'], 'roundtrips': {}, 'checks': [],
        'new_worlds_drawn': 0, 'model_refits': 0, 'separate_patch_restore_rpcs': 0,
        'active_model_modified': False, 'production_eligible': False,
        'general_production_ndu_claimed': False, 'all_real_cost_contexts_claimed': False,
        'market_law_authenticated': False, 'full_train64_owner_adoption_claimed': False}
    started = time.monotonic()

    def check(name, value):
        report['checks'].append({'name': name, 'passed': bool(value)})
        assert value, name

    try:
        for name, pin in plan['execution_sources'].items():
            pinned(task / name, pin['sha256'], pin['bytes'])
        build = json.loads(pinned(Path(plan['build_result_path']), plan['build_result_sha256'], 1024**2))
        check('actual_full_runtime_build_pass', build['status'] == 'PASS'
              and build['source_unchanged'] and build['binary']['sha256'] == plan['binary_sha256'])
        binary = Path(plan['binary_path'])
        pinned(binary, plan['binary_sha256'], plan['binary_bytes'])
        manifest = json.loads(pinned(Path(plan['source_manifest_path']), plan['source_manifest_sha256'], 512*1024))
        source_root = Path(plan['source_root'])

        def source_check():
            for name, pin in manifest.items():
                pinned(source_root / name, pin['sha256'], pin['bytes'])
            check('compiled_source_identity_27', implementation(source_root) == plan['implementation_sha256'])

        source_check()
        raw_inputs = {name: pinned(task / 'inputs' / name, pin['sha256'], pin['bytes'])
                      for name, pin in plan['inputs'].items()}
        base, packet = raw_inputs['trained.json'], raw_inputs['environment.json']
        check('full_trained_checkpoint_and_environment_pins', sha(base) == TRAINED_SHA and sha(packet) == PACKET_SHA)
        fixture, state = output / 'fixtures', output / 'state'
        fixture.mkdir(mode=0o700)
        state.mkdir(mode=0o700)
        source = fixture / 'true-trained.safetensors'
        original = overlay(base)
        source.write_bytes(original)
        wrong_source = fixture / 'derived.safetensors'
        wrong_bytes = overlay(raw_inputs['derived.json'])
        wrong_source.write_bytes(wrong_bytes)
        report['source_overlay'] = {'bytes': len(original), 'sha256': sha(original), 'checkpoint_sha256': TRAINED_SHA}
        config = output / 'runtime.json'
        config.write_bytes(encoded({'state_dir': str(state), 'controller_workspace_roots': [str(fixture)],
            'hosts': {'disabled_fixture': {'ssh_target': 'never-connect.invalid', 'platform': 'linux',
            'remote_state_dir': str(output / 'never-launch'), 'allow_execute': False, 'allow_pty': False,
            'allow_write': False, 'allow_job_network': False, 'allow_detached_fallback': False}}, 'weight_workers': {}}))
        check('fixed_runtime_environment', plan['runtime_env'] == {'RUST_MIN_STACK': '16777216', 'TOKIO_WORKER_THREADS': '2'})
        os.environ.update(plan['runtime_env'])
        client = Client(binary, config, fixture, output, 1, transcript, tool_timeout_seconds=420)
        listing = client.rpc('tools/list', {})['result']
        tools = {item['name']: item for item in listing['tools']}
        check('actual_registered_tool', TOOL in tools)
        schema = tools[TOOL]['inputSchema']
        check('ndu_profile_and_typed_environment_exposed', 'environment_reference' in schema['properties']
              and PROFILE in json.dumps(schema))
        (output / 'TOOL_SCHEMA.json').write_bytes(encoded(tools[TOOL]))
        report['tool_schema_sha256'] = sha(encoded(tools[TOOL]))
        report['tool_count'] = len(tools)
        common = {'operation': 'roundtrip', 'profile': PROFILE,
            'expected_implementation_sha256': plan['implementation_sha256'],
            'environment_reference': {'packet_json': packet.decode(), 'expected_packet_sha256': PACKET_SHA},
            'path': str(source), 'expected_sha256': sha(original),
            'checkpoint_json': base.decode(), 'expected_checkpoint_sha256': TRAINED_SHA,
            'maximum_update_l2_norm': 128., 'declared_edit_cost': 0., 'minimum_net_gain': 0.}

        def arguments(case):
            candidate = raw_inputs[case['candidate_file']]
            worlds = [{'public_json': raw_inputs[name].decode(), 'expected_public_sha256': sha(raw_inputs[name])}
                      for name in case['world_files']]
            return dict(common, candidate_checkpoint_json=candidate.decode(),
                        expected_candidate_checkpoint_sha256=sha(candidate), worlds=worlds)

        prior_receipts = {}
        for case in plan['roundtrips']:
            label = case['label']
            check(label + '_pre_effect_compensation_window', time.monotonic() - started <= 120)
            check(label + '_rollback_disk_reserve', shutil.disk_usage(output).free >= 64*1024**2)
            args = arguments(case)
            result = client.call(TOOL, args)
            (output / (label + '.json')).write_bytes(encoded(result))
            quality = json.loads(raw_inputs[case['expected_quality_file']])
            check(label + '_quality_matches_exact_prior_reader', encoded(result['quality']) == encoded(quality))
            check(label + '_acceptance', result['accepted'] is case['accepted'])
            check(label + '_durable_completion', result['current_durable_completion'] is True)
            check(label + '_native_compensation_confirmed', result['restored_original_bytes'] is True)
            check(label + '_source_untouched', source.read_bytes() == original)
            restored, candidate = Path(result['restoration']['artifact_path']), Path(result['candidate']['artifact_path'])
            check(label + '_owner_paths_confined', restored.is_relative_to(state) and candidate.is_relative_to(state))
            check(label + '_whole_artifact_inverse', restored.read_bytes() == original)
            check(label + '_actual_candidate_owner_bytes', candidate.read_bytes() == original[:-34592] + words(args['candidate_checkpoint_json'].encode()))
            check(label + '_no_adoption', result['production_eligible'] is False and result['incumbent_adoption'] is False)
            check(label + '_fixed_reference_objective', result['quality']['profile'] == PROFILE
                  and result['quality']['environment_reference_sha256'] == PACKET_SHA)
            if case.get('replay_of'):
                before = prior_receipts[case['replay_of']]
                check(label + '_exact_completion_replay', result['completed_request_revalidated']
                      and result['completion_sha256'] == before['completion_sha256']
                      and result['semantic_sha256'] == before['semantic_sha256'])
            if case.get('negative_state_required'):
                check(label + '_actual_negative_states', any(w['all_augmented_states']['strict_negative'] > 0
                      for w in result['quality']['worlds']))
                check(label + '_complete_cohort_after_first_negative', result['quality']['complete_requested_cohort_evaluated']
                      and result['quality']['worlds_checked'] == 2)
            if case.get('positive_mean_required'):
                check(label + '_mean_gain_cannot_override_local_loss', result['quality']['uniform_cohort_mean_cost_only_ndu_gain']['display_only'][0] > 0)
            prior_receipts[label] = result
            report['roundtrips'][label] = {'receipt_sha256': sha(encoded(result)), 'quality': result['quality'],
                'accepted': result['accepted'], 'journal_id': result['journal_id'],
                'intent_sha256': result['intent_sha256'], 'completion_sha256': result['completion_sha256'],
                'semantic_sha256': result['semantic_sha256'], 'whole_artifact_inverse_verified': True}
        check('changed_candidates_and_worlds_bind_distinct_journals', len({x['journal_id'] for x in prior_receipts.values()}) == 3)
        first = arguments(plan['roundtrips'][0])
        before = owner_files(state)
        for name, bad in [
            ('wrong_reference_self_rebound', dict(first, environment_reference={
                'packet_json': packet.decode() + ' ', 'expected_packet_sha256': sha(packet + b' ')})),
            ('wrong_full_baseline_overlay', dict(first, path=str(wrong_source), expected_sha256=sha(wrong_bytes))),
            ('old_profile_with_new_reference', dict(first, profile='hepta.joint-renewal.normalized-policy-delta-guard.v1')),
        ]:
            check(name + '_bounded_remaining_window', time.monotonic() - started <= 120)
            refusal = client.call(TOOL, bad, expect_error=True)
            (output / (name + '.json')).write_bytes(encoded(refusal))
            check(name + '_pre_effect_refusal', owner_files(state) == before)
        check('no_separate_patch_or_restore_calls', all(x.get('request', {}).get('params', {}).get('name')
            not in ['weight_artifact_patch', 'weight_artifact_restore'] for x in transcript))
        client.close()
        check('owned_runtime_normal_eof', client.process.returncode == 0)
        source_check()
        for name, raw in raw_inputs.items():
            check('input_unchanged_' + name, (task / 'inputs' / name).read_bytes() == raw)
        report['status'] = 'PASS'
    except BaseException as error:
        report.update(status='FAIL', error=repr(error), traceback=traceback.format_exc())
    finally:
        if client is not None:
            report['cleanup'] = cleanup_owned(client)
        # A failure must retain the original exception even if this independent
        # final identity observation also fails. It never compensates artifacts.
        final_readback = {'verified': False, 'artifact_compensation_claimed': False}
        try:
            for name, pin in plan['execution_sources'].items():
                pinned(task / name, pin['sha256'], pin['bytes'])
            final_manifest = json.loads(pinned(Path(plan['source_manifest_path']),
                plan['source_manifest_sha256'], 512*1024))
            for name, pin in final_manifest.items():
                pinned(Path(plan['source_root']) / name, pin['sha256'], pin['bytes'])
            for name, pin in plan['inputs'].items():
                pinned(task / 'inputs' / name, pin['sha256'], pin['bytes'])
            pinned(Path(plan['binary_path']), plan['binary_sha256'], plan['binary_bytes'])
            final_readback['verified'] = True
        except BaseException as error:
            final_readback['error'] = repr(error)
            if report['status'] == 'PASS':
                report.update(status='FAIL', error='final identity readback failed: ' + repr(error),
                              traceback=traceback.format_exc())
        report['final_source_input_binary_readback'] = final_readback
        raw = encoded(transcript)
        (output / 'RPC_TRANSCRIPT.json.gz').write_bytes(gzip.compress(raw, mtime=0))
        report['rpc_count'] = sum('request' in item for item in transcript)
        report['transcript_sha256'] = sha(raw)
        report['compressed_transcript_sha256'] = sha((output / 'RPC_TRANSCRIPT.json.gz').read_bytes())
        report['wall_seconds'] = time.monotonic() - started
        (output / 'RESULT.json').write_bytes(encoded(report))
        print(json.dumps({'status': report['status'], 'checks': len(report['checks']),
            'rpc_count': report['rpc_count'], 'wall_seconds': report['wall_seconds'], 'error': report.get('error')}, sort_keys=True))
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
