"""Two fixed full-owner NDU transactions for the already qualified joint91."""
from pathlib import Path
from fractions import Fraction as Q
import gzip
import json
import os
import shutil
import struct
import sys
import time
import traceback

from mcp_transport import Client, encoded
from owned_cleanup import cleanup_owned
from prior_owner_stdio import implementation, overlay, pinned, sha, words

TOOL = 'weight_policy_semantic_roundtrip'
PROFILE = 'hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1'


def exact(value):
    coefficient = Q(int(value['numerator_hex'], 16), value['denominator_u64'])
    exponent = value['binary_exponent']
    return coefficient * (Q(2**exponent) if exponent >= 0 else Q(1, 2**(-exponent)))


def main():
    os.umask(0o077)
    task = Path(sys.argv[1])
    plan_raw = (task / 'PLAN.json').read_bytes()
    assert len(sys.argv) == 3 and sha(plan_raw) == sys.argv[2]
    plan = json.loads(plan_raw)
    output = task / 'output'
    output.mkdir(mode=0o700, exist_ok=False)
    transcript, client = [], None
    report = {'schema': 'hepta.train64.joint91.two-half-ndu-owner.v1', 'status': 'RUNNING',
              'plan_sha256': sha(plan_raw), 'checks': [], 'roundtrips': [],
              'ndu_owner_qualified': False, 'complete_64_worlds': False,
              'whole_artifact_inverse_both_halves': False, 'production_adoption': False,
              'all_real_cost_contexts_claimed': False, 'market_law_authenticated': False,
              'new_draws': 0, 'optimizer_calls': 0, 'separate_restore_rpcs': 0,
              'prior_native_result_sha256': plan['prior_native_result_sha256'],
              'original_sha256': plan['trained_sha256'], 'candidate_sha256': plan['candidate_sha256'],
              'binary_sha256': plan['binary_sha256'], 'implementation_sha256': plan['implementation_sha256']}
    started = time.monotonic()
    raw_inputs, fixture_source, original = {}, None, None

    def check(name, value):
        report['checks'].append({'name': name, 'passed': bool(value)})
        assert value, name

    def quality_check(name, value):
        # A quality rejection is retained and does not omit the other fixed half.
        report['checks'].append({'name': name, 'passed': bool(value), 'quality_gate': True})
        return bool(value)

    def source_check():
        manifest = json.loads(pinned(Path(plan['source_manifest_path']), plan['source_manifest_sha256'], 512*1024))
        for name, pin in manifest.items():
            pinned(Path(plan['source_root']) / name, pin['sha256'], pin['bytes'])
        check('compiled_source_identity_27', implementation(Path(plan['source_root'])) == plan['implementation_sha256'])

    try:
        for name, pin in plan['execution_sources'].items():
            pinned(task / name, pin['sha256'], pin['bytes'])
        prior_plan = json.loads((task / 'PRIOR_STDIO_PLAN.json').read_bytes())
        prior_owner = json.loads((task / 'PRIOR_STDIO_RESULT.json').read_bytes())
        check('prior_actual_owner_pass', prior_owner['status'] == 'PASS'
              and prior_owner['final_source_input_binary_readback']['verified'])
        check('unchanged_qualified_owner_identity', all(plan[k] == prior_plan[k] for k in [
            'binary_path', 'binary_sha256', 'binary_bytes', 'implementation_sha256',
            'source_root', 'source_manifest_path', 'source_manifest_sha256', 'build_result_path', 'build_result_sha256']))
        build = json.loads(pinned(Path(plan['build_result_path']), plan['build_result_sha256'], 1024**2))
        check('actual_full_runtime_build_pass', build['status'] == 'PASS' and build['source_unchanged']
              and build['binary']['sha256'] == plan['binary_sha256'])
        pinned(Path(plan['binary_path']), plan['binary_sha256'], plan['binary_bytes'])
        source_check()
        input_manifest = json.loads(pinned(task / 'inputs/INPUT_MANIFEST.json', plan['input_manifest_sha256'], 65536))
        check('exact_input_manifest_set', sorted(input_manifest) == sorted(plan['inputs']))
        raw_inputs = {name: pinned(task / 'inputs' / name, pin['sha256'], pin['bytes'])
                      for name, pin in plan['inputs'].items()}
        for name, pin in input_manifest.items():
            check('export_input_identity_' + name, pin['bytes'] == len(raw_inputs[name])
                  and pin['sha256'] == sha(raw_inputs[name]))
        prior = json.loads(raw_inputs['prior_native_RESULT.json'])
        check('prior_dual_native_complete', prior['native_quality_qualified']
              and prior['joint_finite_TRAIN_reference_qualified'] and len(prior['worlds']) == 64
              and [w['ordinal'] for w in prior['worlds']] == list(range(64)))
        base, candidate, packet = [raw_inputs[n] for n in ['trained.json', 'candidate.json', 'environment.json']]
        check('full_checkpoint_environment_pins', sha(base) == plan['trained_sha256']
              and sha(candidate) == plan['candidate_sha256'] and sha(packet) == plan['environment_reference_sha256'])
        old_words, new_words = words(base), words(candidate)
        changed = [i for i in range(4324) if old_words[8*i:8*i+8] != new_words[8*i:8*i+8]]
        allowed = set(range(4128, 4272)) | {4320, 4321, 4322}
        check('actual_91_words_and_4177_protected', len(changed) == 91 and all(i in allowed for i in changed))
        old_model, new_model = json.loads(base), json.loads(candidate)
        old_model.pop('network'); new_model.pop('network')
        check('nonnetwork_fields_unchanged', old_model == new_model)
        differences = [Q(b) - Q(a) for a, b in zip(struct.unpack('<4324d', old_words), struct.unpack('<4324d', new_words))]
        check('exact_native_L2_budget', sum(x*x for x in differences) <= 128**2)
        check('exact_compiler_L1_Linf_budget', sum(abs(x) for x in differences) <= 128
              and max(map(abs, differences)) <= 16)
        report['changed_word_indices'] = changed
        report['exact_update_norms'] = {'l1': str(sum(map(abs, differences))),
                                       'linf': str(max(map(abs, differences))),
                                       'l2_squared': str(sum(x*x for x in differences))}
        fixture, state = output / 'fixtures', output / 'state'
        fixture.mkdir(mode=0o700); state.mkdir(mode=0o700)
        fixture_source = fixture / 'true-trained.safetensors'
        original = overlay(base)
        fixture_source.write_bytes(original)
        report['source_overlay'] = {'bytes': len(original), 'sha256': sha(original), 'checkpoint_sha256': sha(base)}
        config = output / 'runtime.json'
        config.write_bytes(encoded({'state_dir': str(state), 'controller_workspace_roots': [str(fixture)],
            'hosts': {'disabled_fixture': {'ssh_target': 'never-connect.invalid', 'platform': 'linux',
            'remote_state_dir': str(output / 'never-launch'), 'allow_execute': False, 'allow_pty': False,
            'allow_write': False, 'allow_job_network': False, 'allow_detached_fallback': False}}, 'weight_workers': {}}))
        check('fixed_runtime_environment', plan['runtime_env'] == {'RUST_MIN_STACK': '16777216', 'TOKIO_WORKER_THREADS': '2'})
        os.environ.update(plan['runtime_env'])
        client = Client(Path(plan['binary_path']), config, fixture, output, 1, transcript, tool_timeout_seconds=420)
        listing = client.rpc('tools/list', {})['result']
        registry = {x['name']: x for x in listing['tools']}
        check('actual_registered_ndu_tool', TOOL in registry and PROFILE in json.dumps(registry[TOOL]))
        (output / 'TOOL_SCHEMA.json').write_bytes(encoded(registry[TOOL]))
        common = {'operation': 'roundtrip', 'profile': PROFILE,
            'expected_implementation_sha256': plan['implementation_sha256'],
            'environment_reference': {'packet_json': packet.decode(), 'expected_packet_sha256': sha(packet)},
            'path': str(fixture_source), 'expected_sha256': sha(original),
            'checkpoint_json': base.decode(), 'expected_checkpoint_sha256': sha(base),
            'candidate_checkpoint_json': candidate.decode(), 'expected_candidate_checkpoint_sha256': sha(candidate),
            'maximum_update_l2_norm': 128., 'declared_edit_cost': 0., 'minimum_net_gain': 0.}
        all_worlds = []
        for half in plan['halves']:
            label, ordinals = half['label'], half['ordinals']
            check(label + '_fixed_order', ordinals == list(range(half['start'], half['start']+32)))
            check(label + '_pre_effect_compensation_window', time.monotonic() - started <= 120)
            check(label + '_rollback_disk_reserve', shutil.disk_usage(output).free >= 64*1024**2)
            worlds = [{'public_json': raw_inputs['world_%02d.json' % i].decode(),
                       'expected_public_sha256': prior['worlds'][i]['public_sha256']} for i in ordinals]
            args = dict(common, worlds=worlds)
            request_raw = encoded(args)
            check(label + '_actual_typed_request_within_3MiB', len(request_raw) <= 3*1024**2
                  and len(request_raw) == half['typed_request_bytes'] and sha(request_raw) == half['typed_request_sha256'])
            (output / (label + '.request.json')).write_bytes(request_raw)
            result = client.call(TOOL, args)
            result_raw = encoded(result)
            (output / (label + '.response.json')).write_bytes(result_raw)
            check(label + '_returned_source_profile_identity', result['implementation_sha256'] == plan['implementation_sha256']
                  and result['profile'] == PROFILE and result.get('quality_error') is None
                  and result.get('restoration_error') is None)
            check(label + '_durable_completion', result['current_durable_completion'] is True)
            check(label + '_native_compensation_confirmed', result['restored_original_bytes'] is True)
            check(label + '_source_untouched', fixture_source.read_bytes() == original)
            restored, artifact = Path(result['restoration']['artifact_path']), Path(result['candidate']['artifact_path'])
            check(label + '_owner_paths_confined', not restored.is_symlink() and not artifact.is_symlink()
                  and restored.resolve(strict=True).is_relative_to(state.resolve())
                  and artifact.resolve(strict=True).is_relative_to(state.resolve()))
            check(label + '_whole_artifact_inverse', pinned(restored, sha(original), len(original)) == original)
            expected_candidate = original[:-34592] + new_words
            check(label + '_candidate_bytes_exact', pinned(artifact, sha(expected_candidate), len(expected_candidate)) == expected_candidate)
            journal_id = result['journal_id']
            check(label + '_canonical_journal_id', journal_id == 'wgj1_' + result['intent_sha256']
                  and len(result['intent_sha256']) == 64 and all(c in '0123456789abcdef' for c in result['intent_sha256']))
            journal = state / 'weight-guard-journal-v1' / journal_id
            intent_bytes = pinned(journal / 'intent.json', result['intent_sha256'], 3*1024**2)
            completion_bytes = pinned(journal / 'completion.json', result['completion_sha256'], 3*1024**2)
            completion = json.loads(completion_bytes)
            check(label + '_durable_completion_binding', completion['journal_id'] == journal_id
                  and completion['intent_sha256'] == result['intent_sha256']
                  and completion['semantic_sha256'] == result['semantic_sha256'])
            (output / (label + '.intent.json')).write_bytes(intent_bytes)
            (output / (label + '.completion.json')).write_bytes(completion_bytes)
            check(label + '_no_adoption', result['production_eligible'] is False and result['incumbent_adoption'] is False)
            quality = result['quality']
            expected = [prior['worlds'][i]['ndu_native_quality'] for i in ordinals]
            quality_check(label + '_world_quality_exact_prior_reader', encoded(quality['worlds']) == encoded(expected))
            quality_check(label + '_complete_half', quality['complete_requested_cohort_evaluated']
                          and quality['worlds_requested'] == quality['worlds_checked'] == 32)
            quality_check(label + '_state_and_cost_counts', quality['states_enumerated'] == half['native_states']
                          and quality['augmented_states_checked'] == half['augmented_states'])
            quality_check(label + '_all_state_gate', quality['all_augmented_state_cost_only_ndu_noninferiority'])
            gain = quality['uniform_cohort_mean_cost_only_ndu_gain']
            means = [sum(exact(w['root_cost_only_ndu_gain'][side]) for w in expected)/32 for side in ['lo', 'hi']]
            quality_check(label + '_exact_mean_matches_32_roots', [exact(gain[k]) for k in ['lo', 'hi']] == means)
            quality_check(label + '_strict_positive_mean', exact(gain['lo']) > 0)
            quality_check(label + '_acceptance', result['accepted'] is True and quality['accepted'] is True
                          and quality['full_requested_cohort_qualified'] is True)
            check(label + '_reference_profile', quality['profile'] == PROFILE
                  and quality['environment_reference_sha256'] == sha(packet))
            report['roundtrips'].append({'label': label, 'ordinals': ordinals,
                'request_sha256': sha(request_raw), 'response_sha256': sha(result_raw),
                'accepted': result['accepted'], 'quality': quality, 'journal_id': result['journal_id'],
                'intent_sha256': result['intent_sha256'], 'completion_sha256': result['completion_sha256'],
                'semantic_sha256': result['semantic_sha256'], 'whole_artifact_inverse_verified': True,
                'durable_intent_and_completion_readback': True,
                'candidate_artifact_sha256': sha(expected_candidate), 'restored_artifact_sha256': sha(original)})
            all_worlds += quality['worlds']
        check('two_complete_fixed_halves', len(report['roundtrips']) == 2 and len(all_worlds) == 64)
        check('two_distinct_durable_journals', len({x['journal_id'] for x in report['roundtrips']}) == 2)
        report['complete_64_worlds'] = True
        report['whole_artifact_inverse_both_halves'] = True
        report['states_enumerated'] = sum(w['native_states'] for w in all_worlds)
        report['augmented_states_checked'] = sum(w['augmented_states'] for w in all_worlds)
        means64 = [sum(exact(w['root_cost_only_ndu_gain'][s]) for w in all_worlds)/64 for s in ['lo', 'hi']]
        report['exact_uniform_64_world_mean'] = [str(x) for x in means64]
        report['uniform_64_world_mean_display'] = [float(x) for x in means64]
        quality_check('overall_exact_mean_matches_prior_64', means64 == list(map(Q, prior['ndu_mean_gain'])))
        quality_check('overall_exact_199931_closure', report['states_enumerated'] == 29215
                      and report['augmented_states_checked'] == 199931)
        check('only_two_transaction_calls', sum(x.get('request', {}).get('method') == 'tools/call' for x in transcript) == 2
              and all(x.get('request', {}).get('params', {}).get('name') not in ['weight_artifact_patch', 'weight_artifact_restore'] for x in transcript))
        client.close()
        check('owned_runtime_normal_eof', client.process.returncode == 0)
        report['status'] = 'COMPARISON_COMPLETED'
        report['ndu_owner_qualified'] = all(c['passed'] for c in report['checks'])
    except BaseException as error:
        report.update(status='FAIL', ndu_owner_qualified=False, error=repr(error), traceback=traceback.format_exc())
    finally:
        if client is not None:
            report['cleanup'] = cleanup_owned(client)
        try:
            for name, pin in plan['execution_sources'].items():
                pinned(task / name, pin['sha256'], pin['bytes'])
            for name, pin in plan['inputs'].items():
                pinned(task / 'inputs' / name, pin['sha256'], pin['bytes'])
            pinned(task / 'inputs/INPUT_MANIFEST.json', plan['input_manifest_sha256'], 65536)
            pinned(Path(plan['binary_path']), plan['binary_sha256'], plan['binary_bytes'])
            source_check()
            if fixture_source is not None:
                check('final_original_source_untouched', fixture_source.read_bytes() == original)
            report['final_source_input_binary_readback'] = True
        except BaseException as error:
            report.update(final_source_input_binary_readback=False, ndu_owner_qualified=False,
                          final_readback_error=repr(error), status='FAIL')
        report['rpc_count'] = sum('request' in x for x in transcript)
        raw = encoded(transcript)
        compressed = gzip.compress(raw, mtime=0)
        (output / 'RPC_TRANSCRIPT.json.gz').write_bytes(compressed)
        report['transcript_sha256'] = sha(raw)
        report['compressed_transcript_sha256'] = sha(compressed)
        report['wall_seconds'] = time.monotonic() - started
        (output / 'RESULT.json').write_bytes(encoded(report))
        print(json.dumps({'status': report['status'], 'ndu_owner_qualified': report['ndu_owner_qualified'],
                          'complete_64_worlds': report['complete_64_worlds'], 'checks': len(report['checks']),
                          'rpc_count': report['rpc_count'], 'wall_seconds': report['wall_seconds'],
                          'result_bytes': (output / 'RESULT.json').stat().st_size,
                          'result_sha256': sha((output / 'RESULT.json').read_bytes()),
                          'mean': report.get('uniform_64_world_mean_display'), 'error': report.get('error')}, sort_keys=True))
    return 0 if report['status'] == 'COMPARISON_COMPLETED' else 1


if __name__ == '__main__':
    raise SystemExit(main())
