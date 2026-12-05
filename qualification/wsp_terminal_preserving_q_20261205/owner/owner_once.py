"""One full64 all-cost owner transaction for the prequalified T61 candidate."""
from fractions import Fraction as Q
from pathlib import Path
import copy
import gzip
import json
import os
import shutil
import struct
import sys
import time
import traceback

from mcp_transport import Client
from owned_cleanup import cleanup_owned
from prior_owner_checks import (OWNER_SHA, PACKET_SHA, PROFILE, TRAINED_SHA,
    encoded, implementation, overlay, pinned, sha, top_raw, words)

CANDIDATE_SHA = 'b30172388ef98765eb05e4859b71cb851086a91ded18acaacc225280c1f8f921'
PRIOR_SHA = '710406f1157d6e47eca16046841be15e64a32e1e66bb7cad270e1332a2829d15'
TOOL = 'weight_policy_semantic_roundtrip'


def exact(value):
    n, e, d = int(value['numerator_hex'], 16), value['binary_exponent'], value['denominator_u64']
    assert type(e) is int and type(d) is int and 0 < d <= 128
    return Q(n, d) * Q(2) ** e


def band(value):
    return [exact(value[k]) for k in ('lo', 'hi')]


def main():
    os.umask(0o077)
    assert len(sys.argv) == 3
    task = Path(sys.argv[1])
    plan_raw = pinned(task / 'PLAN.json', sys.argv[2], 128 * 1024)
    plan = json.loads(plan_raw)
    output = task / 'output'
    output.mkdir(mode=0o700, exist_ok=False)
    start = time.monotonic()
    transcript, client, original, source = [], None, None, None
    report = {'schema': 'hepta.train64.terminal61.all-cost-owner.v1', 'status': 'RUNNING',
        'plan_sha256': sha(plan_raw), 'checks': [], 'all_cost_owner_qualified': False,
        'new_worlds_drawn': 0, 'model_refits': 0, 'separate_patch_restore_rpcs': 0,
        'production_eligible': False, 'incumbent_adoption': False, 'active_model_modified': False,
        'full_requested_cohort': 64, 'candidate_sha256': CANDIDATE_SHA,
        'prior_native_result_sha256': PRIOR_SHA, 'scope': 'fixed TRAIN64 reference and all nonnegative additional costs'}

    def check(name, condition):
        report['checks'].append({'name': name, 'passed': bool(condition)})
        assert condition, name

    def quality_check(name, condition):
        report['checks'].append({'name': name, 'passed': bool(condition), 'quality_gate': True})
        return bool(condition)

    def final_identity():
        assert pinned(task / 'PLAN.json', sha(plan_raw), 128 * 1024) == plan_raw
        for name, pin in plan['execution_sources'].items():
            pinned(task / name, pin['sha256'], pin['bytes'])
        for name, pin in plan['inputs'].items():
            pinned(task / 'inputs' / name, pin['sha256'], pin['bytes'])
        pinned(task / 'inputs/INPUT_MANIFEST.json', plan['input_manifest_sha256'], 64 * 1024)
        pinned(Path(plan['binary_path']), plan['binary_sha256'], plan['binary_bytes'])
        manifest = json.loads(pinned(Path(plan['source_manifest_path']), plan['source_manifest_sha256'], 512 * 1024))
        assert len(manifest) == 759
        for name, pin in manifest.items():
            pinned(Path(plan['source_root']) / name, pin['sha256'], pin['bytes'])
        assert implementation(Path(plan['source_root'])) == OWNER_SHA == plan['implementation_sha256']
        pinned(Path(plan['build_result_path']), plan['build_result_sha256'], 1024**2)
        pinned(Path(plan['negative_owner_plan_path']), plan['negative_owner_plan_sha256'], 128*1024)

    try:
        final_identity()
        build = json.loads(pinned(Path(plan['build_result_path']), plan['build_result_sha256'], 1024**2))
        check('qualified_complete_cli_build', build['status'] == 'PASS' and build['final_identity_errors'] == []
            and build['source_file_count'] == 759 and build['binary']['sha256'] == plan['binary_sha256'])
        negative = json.loads(pinned(Path(plan['negative_owner_result_path']), plan['negative_owner_result_sha256'], 2 * 1024**2))
        negative_plan_raw = pinned(Path(plan['negative_owner_plan_path']), plan['negative_owner_plan_sha256'], 128*1024)
        negative_plan = json.loads(negative_plan_raw)
        check('same_source_actual_negative_owner_qualified', negative['status'] == 'PASS'
            and negative['final_source_input_binary_readback']['verified']
            and negative['negative_candidate'] == '1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead'
            and negative['plan_sha256'] == sha(negative_plan_raw)
            and all(plan[k] == negative_plan[k] for k in ('binary_path','binary_sha256','binary_bytes',
                'source_root','source_manifest_path','source_manifest_sha256','implementation_sha256')))
        raw = {n: pinned(task / 'inputs' / n, p['sha256'], p['bytes']) for n, p in plan['inputs'].items()}
        manifest = json.loads(pinned(task / 'inputs/INPUT_MANIFEST.json', plan['input_manifest_sha256'], 64 * 1024))
        check('exact_input_manifest', manifest == plan['inputs'])
        base, candidate, packet = [raw[n] for n in ('trained.json', 'candidate.json', 'environment.json')]
        check('fixed_trained_candidate_reference', (sha(base), sha(candidate), sha(packet)) ==
            (TRAINED_SHA, CANDIDATE_SHA, PACKET_SHA))
        check('native_result_identity', sha(raw['prior_native_RESULT.json']) == PRIOR_SHA)
        prior = json.loads(raw['prior_native_RESULT.json'])
        check('prior_actual_complete_dual_native_pass', prior['status'] == 'COMPARISON_COMPLETED'
            and prior['inputs_unchanged'] and prior['joint_all_cost_TRAIN_reference_qualified']
            and prior['native_model_calls'] == 64 and len(prior['worlds']) == 64
            and [w['ordinal'] for w in prior['worlds']] == list(range(64)))
        check('frozen_owner_cohort', plan['ordinals'] == list(range(64))
            and prior['ndu_evaluation_queries'] == 102301 and prior['ndu_comparison_knots'] == 70251)
        original_words, candidate_words = words(base), words(candidate)
        check('actual_F64_payload_dimensions', len(original_words) == len(candidate_words) == 34592)
        changes = [i for i in range(4324) if original_words[i*8:i*8+8] != candidate_words[i*8:i*8+8]]
        allowed = set(range(4128, 4272)) | {4320, 4321, 4322}
        check('61_actual_Q_changes_4177_protected', len(changes) == 61 and set(changes) <= allowed)
        a, b = json.loads(base), json.loads(candidate)
        a.pop('network'); b.pop('network')
        check('full_nonneural_fields_preserved', a == b)
        diffs = [Q(b) - Q(a) for a, b in zip(struct.unpack('<4324d', original_words), struct.unpack('<4324d', candidate_words))]
        check('exact_L1_Linf_and_owner_L2_budgets', sum(map(abs, diffs)) <= 128
            and max(map(abs, diffs)) <= 16 and sum(x*x for x in diffs) <= 128**2)
        report['changed_word_indices'] = changes
        report['exact_update_norms'] = {'L1': str(sum(map(abs, diffs))),
            'Linf': str(max(map(abs, diffs))), 'L2_squared': str(sum(x*x for x in diffs))}
        worlds = []
        expected = []
        used = 0
        for i in plan['ordinals']:
            public = raw['world_%02d.json' % i]
            check('world_%02d_public_identity' % i, sha(public) == prior['worlds'][i]['public_sha256'])
            worlds.append({'public_json': public.decode(), 'expected_public_sha256': sha(public)})
            q = copy.deepcopy(prior['worlds'][i]['ndu_native_quality'])
            prior_used = 0 if i % 2 == 0 else prior['worlds'][i-1]['ndu_native_quality']['evaluation_queries']
            check('world_%02d_original_pair_remaining_cap' % i,
                q['maximum_evaluation_queries'] == min(65536, 131072-prior_used))
            limit = min(65536, 131072-used)
            check('world_%02d_whole_cohort_query_budget' % i, 0 < q['evaluation_queries'] <= limit)
            q['maximum_evaluation_queries'] = limit
            expected.append(q)
            used += q['evaluation_queries']
        check('all64_query_total_under_unchanged_cap', used == 102301 <= 131072)
        fixture, state = output / 'fixtures', output / 'state'
        fixture.mkdir(mode=0o700); state.mkdir(mode=0o700)
        source = fixture / 'true-trained.safetensors'
        original = overlay(base)
        source.write_bytes(original)
        check('frozen_full_overlay_identity', {'bytes': len(original), 'sha256': sha(original)} == plan['source_overlay'])
        config = output / 'runtime.json'
        config.write_bytes(encoded({'state_dir': str(state), 'controller_workspace_roots': [str(fixture)],
            'hosts': {'disabled_fixture': {'ssh_target': 'never-connect.invalid', 'platform': 'linux',
                'remote_state_dir': str(output / 'never-launch'), 'allow_execute': False, 'allow_pty': False,
                'allow_write': False, 'allow_job_network': False, 'allow_detached_fallback': False}}, 'weight_workers': {}}))
        check('qualified_runtime_environment', plan['runtime_env'] == {'RUST_MIN_STACK': '16777216', 'TOKIO_WORKER_THREADS': '2'})
        os.environ.update(plan['runtime_env'])
        client = Client(Path(plan['binary_path']), config, fixture, output, 1, transcript, tool_timeout_seconds=420)
        registry = {x['name']: x for x in client.rpc('tools/list', {})['result']['tools']}
        check('actual_registered_all_cost_tool', TOOL in registry and PROFILE in json.dumps(registry[TOOL])
            and 'environment_reference' in registry[TOOL]['inputSchema']['properties'])
        (output / 'TOOL_SCHEMA.json').write_bytes(encoded(registry[TOOL]))
        args = {'operation': 'roundtrip', 'profile': PROFILE, 'expected_implementation_sha256': OWNER_SHA,
            'environment_reference': {'packet_json': packet.decode(), 'expected_packet_sha256': PACKET_SHA},
            'path': str(source), 'expected_sha256': sha(original), 'checkpoint_json': base.decode(),
            'expected_checkpoint_sha256': TRAINED_SHA, 'candidate_checkpoint_json': candidate.decode(),
            'expected_candidate_checkpoint_sha256': CANDIDATE_SHA, 'worlds': worlds,
            'maximum_update_l2_norm': 128.0, 'declared_edit_cost': 0.0, 'minimum_net_gain': 0.0}
        caller = encoded(args)
        check('exact_caller_request_within_3MiB', len(caller) == plan['caller_request_bytes'] <= 3*1024**2
            and sha(caller) == plan['caller_request_sha256'])
        check('pre_effect_compensation_window', time.monotonic()-start <= 120)
        check('pre_effect_disk_reserve', shutil.disk_usage(output).free >= 64*1024**2)
        (output / 'CALLER_REQUEST.json').write_bytes(caller)
        result = client.call(TOOL, args)
        (output / 'ROUNDTRIP_RESPONSE.json').write_bytes(encoded(result))
        check('returned_source_and_profile_identity', result['profile'] == PROFILE and result['implementation_sha256'] == OWNER_SHA)
        check('native_compensation_and_durable_completion', result['restored_original_bytes'] is True
            and result['current_durable_completion'] is True and result['completed_request_revalidated'] is False)
        quality_check('owner_proof_errors_absent', all(result[k] is None for k in ('quality_error', 'candidate_record_error',
            'candidate_revalidation_error', 'source_revalidation_error', 'restoration_error')))
        check('source_remained_unchanged', pinned(source, sha(original), len(original)) == original)
        expected_candidate = original[:-34592] + candidate_words
        for kind, wanted in [('candidate', expected_candidate), ('restoration', original)]:
            path = Path(result[kind]['artifact_path'])
            check(kind+'_path_confined', path.is_relative_to(state) and path.resolve() == path)
            check(kind+'_whole_bytes_exact', pinned(path, sha(wanted), len(wanted)) == wanted)
        report.update(whole_artifact_inverse_verified=True,candidate_artifact_sha256=sha(expected_candidate),
            restored_artifact_sha256=sha(original))
        check('no_live_adoption', result['production_eligible'] is False and result['incumbent_adoption'] is False
            and result['active_model_modified'] is False)
        check('unchanged_native_compensation_budget', result['caller_cancellation_releases_owner'] is False
            and result['proof_cooperative_seconds'] == 30 and result['owner_readback_cooperative_seconds'] == 360)
        journal = state / 'weight-guard-journal-v1' / result['journal_id']
        check('journal_content_address', result['journal_id'] == 'wgj1_'+result['intent_sha256'])
        intent_raw = pinned(journal/'intent.json', result['intent_sha256'], 3*1024**2)
        completion_raw = pinned(journal/'completion.json', result['completion_sha256'], 3*1024**2)
        (output/'INTENT.json').write_bytes(intent_raw); (output/'COMPLETION.json').write_bytes(completion_raw)
        intent, completion = json.loads(intent_raw), json.loads(completion_raw)
        check('intent_source_model_reference_and_typed_request', all(intent[k] == v for k,v in {
            'profile':PROFILE,'implementation_sha256':OWNER_SHA,'original_complete_checkpoint_sha256':TRAINED_SHA,
            'candidate_complete_checkpoint_sha256':CANDIDATE_SHA,'original_complete_overlay_sha256':sha(original),
            'environment_reference_sha256':PACKET_SHA,'request_sha256':result['request_sha256']}.items()))
        check('completion_identity', completion['journal_id'] == result['journal_id']
            and completion['intent_sha256'] == result['intent_sha256'] and completion['semantic_sha256'] == result['semantic_sha256'])
        check('actual_semantic_serialized_bytes', sha(top_raw(completion_raw,'semantic_result')) == result['semantic_sha256'])
        semantic = completion['semantic_result']
        for k in ('quality','candidate','restoration','accepted','outcome','restored_original_bytes','quality_error',
            'candidate_record_error','candidate_revalidation_error','source_revalidation_error','restoration_error'):
            check('semantic_'+k, semantic[k] == result[k])
        check('semantic_publication_owner_errors_absent', semantic['publication_error'] is None and semantic['owner_phase_error'] is None)
        if result.get('first_failure_sha256') is not None:
            failure_raw = pinned(journal/'first_failure.json',result['first_failure_sha256'],3*1024**2)
            failure = json.loads(failure_raw)
            check('retained_first_failure_binding',failure['journal_id']==result['journal_id']
                and failure['intent_sha256']==result['intent_sha256'] and failure['report']['accepted'] is False)
            (output/'FIRST_FAILURE.json').write_bytes(failure_raw)
            report['first_failure_sha256']=result['first_failure_sha256']
        report.update(journal_id=result['journal_id'],intent_sha256=result['intent_sha256'],
            completion_sha256=result['completion_sha256'],semantic_sha256=result['semantic_sha256'],
            request_sha256_caller_json=sha(caller),request_sha256_native_typed=result['request_sha256'])
        quality = result['quality']
        check('complete_quality_record_present',isinstance(quality,dict))
        quality_check('entire_world_quality_after_source_derived_cap_mapping', encoded(quality['worlds']) == encoded(expected))
        quality_check('complete64_fixed_order', len(quality['worlds']) == quality['worlds_requested'] == quality['worlds_checked'] == 64
            and quality['complete_requested_cohort_evaluated'] is True)
        quality_check('complete_exact_native_and_all_cost_domains', quality['states_enumerated'] == 29215
            and quality['evaluation_queries_checked'] == 102301 and quality['comparison_knots_checked'] == 70251)
        quality_check('all_nonnegative_cost_state_gate', quality['all_native_states_all_nonnegative_costs_proved'] is True)
        means = [sum(exact(w['root_cost_only_ndu_gain'][s]) for w in expected)/64 for s in ('lo','hi')]
        quality_check('mean_matches_all64_exact_roots', band(quality['uniform_cohort_mean_cost_only_ndu_gain']) == means
            and band(quality['uniform_cohort_mean_net_gain']) == means == list(map(Q,prior['ndu_mean_gain'])))
        quality_check('strict_C0_mean_gain', means[0] > 0)
        quality_check('all_cost_acceptance', result['accepted'] is True and quality['accepted'] is True
            and quality['full_requested_cohort_qualified'] is True)
        check('fixed_reference_objective', quality['profile'] == PROFILE and quality['environment_reference_sha256'] == PACKET_SHA
            and quality['declared_edit_cost'] == quality['minimum_net_gain'] == 0
            and quality['objective']['discount_raw'] == 2**32 and quality['objective']['terminal_realized_raw'] == [-2**32,0,2**32])
        check('no_strict_all_cost_gain_claim', quality['strict_gain_at_every_cost_claimed'] is False)
        check('one_transaction_no_separate_patch_restore', sum(x.get('request',{}).get('method') == 'tools/call' for x in transcript) == 1
            and all(x.get('request',{}).get('params',{}).get('name') not in ('weight_artifact_patch','weight_artifact_restore') for x in transcript))
        report.update(quality=quality, exact_uniform_64_world_mean=list(map(str,means)),
            uniform_64_world_mean_display=list(map(float,means)), whole_artifact_inverse_verified=True,
            request_sha256_caller_json=sha(caller), request_sha256_native_typed=result['request_sha256'],
            candidate_artifact_sha256=sha(expected_candidate), restored_artifact_sha256=sha(original),
            journal_id=result['journal_id'], intent_sha256=result['intent_sha256'], completion_sha256=result['completion_sha256'],
            semantic_sha256=result['semantic_sha256'],
            all64_quality_fields_verified=encoded(quality['worlds']) == encoded(expected))
        client.close(); check('normal_owned_cli_eof', client.process.returncode == 0)
        report['status'] = 'COMPARISON_COMPLETED'
        report['all_cost_owner_qualified'] = all(x['passed'] for x in report['checks'])
    except BaseException as exc:
        report.update(status='FAIL',all_cost_owner_qualified=False,error=repr(exc),traceback=traceback.format_exc())
    finally:
        if client is not None:
            report['cleanup'] = cleanup_owned(client)
        try:
            final_identity()
            pinned(Path(plan['negative_owner_result_path']),plan['negative_owner_result_sha256'],2*1024**2)
            if source is not None:
                check('final_original_unchanged',pinned(source,sha(original),len(original)) == original)
            report['final_source_input_binary_readback'] = True
        except BaseException as exc:
            report.update(status='FAIL',all_cost_owner_qualified=False,final_source_input_binary_readback=False,final_error=repr(exc))
        report['rpc_count'] = sum('request' in x for x in transcript)
        raw = encoded(transcript); compressed = gzip.compress(raw,mtime=0)
        (output/'RPC_TRANSCRIPT.json.gz').write_bytes(compressed)
        report.update(transcript_sha256=sha(raw),compressed_transcript_sha256=sha(compressed),wall_seconds=time.monotonic()-start)
        result_raw = encoded(report); (output/'RESULT.json').write_bytes(result_raw)
        print(json.dumps({k:report.get(k) for k in ('status','all_cost_owner_qualified','rpc_count','uniform_64_world_mean_display','wall_seconds','error')},sort_keys=True))
    return 0 if report['status'] == 'COMPARISON_COMPLETED' else 1


if __name__ == '__main__':
    raise SystemExit(main())
