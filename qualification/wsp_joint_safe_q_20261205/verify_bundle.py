"""Offline byte, patch, exact-certificate, aggregate and journal verification."""
from collections import Counter
import copy
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import time

from reconstruct_artifacts import Archive

HERE = Path(__file__).resolve().parent
CHECKS = 0


def check(value, label):
    global CHECKS
    CHECKS += 1
    assert value, label


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def model_words(model):
    n = model['network']
    values = [v for row in n['w1'] for v in row] + n['b1']
    values += [v for row in n['w2'] for v in row] + n['b2']
    check(len(values) == 4324, 'model size')
    return [struct.pack('<d', v) for v in values]


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def reconstruct_model(base_raw, patch):
    check(sha(base_raw) == patch['original_sha256'], 'patch baseline')
    base = json.loads(base_raw)
    old = model_words(base)
    model = copy.deepcopy(base)
    indices, differences = [], []
    for row in patch['changes']:
        i = row['index']
        check(i in set(range(4128, 4272)) | {4320, 4321, 4322}, 'Q allowlist')
        check(old[i].hex() == row['old_f64le'], 'original word')
        value = struct.unpack('<d', bytes.fromhex(row['new_f64le']))[0]
        check(struct.pack('<d', value) != old[i], 'changed word')
        if i < 4320:
            model['network']['w2'][(i - 4128) // 48][(i - 4128) % 48] = value
        else:
            model['network']['b2'][i - 4320] = value
        differences.append(F.from_float(value) - F.from_float(struct.unpack('<d', old[i])[0]))
        indices.append(i)
    check(len(set(indices)) == len(indices), 'unique patch words')
    new = model_words(model)
    check(all(new[i] == old[i] for i in range(4324) if i not in indices), 'protected words')
    raw = encoded(model)
    pin = patch['candidate']
    check(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'full original candidate bytes')
    l1, linf = sum(map(abs, differences), F()), max(map(abs, differences), default=F())
    check(l1 <= 128 and linf <= 16, 'exact same parameter budget')
    return raw, {'changed_words': len(indices), 'l1_exact': str(l1), 'linf_exact': str(linf)}


def exact_word(word):
    n, d, e = int(word['numerator_hex'], 16), word['denominator_u64'], word['binary_exponent']
    check(type(d) is int and d > 0 and type(e) is int, 'native rational word')
    return F(n * (1 << max(e, 0)), d * (1 << max(-e, 0)))


def exact_band(band):
    return exact_word(band['lo']), exact_word(band['hi'])


def native_summary(archive, name, expected, complete_manifest):
    result = archive.json(name)
    check(result['status'] == 'COMPARISON_COMPLETED' and result['inputs_unchanged'], 'complete immutable comparison')
    check(result['original_sha256'] == '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937', 'true trained baseline')
    check(result['environment_reference_sha256'] == '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7', 'fixed hybrid reference')
    check(result['native_model_calls'] == 64 and result['linear_model_calls'] == result['ndu_model_calls'] == 32, 'all 64 requested calls')
    check(len(result['calls']) == 64 and Counter(c['kind'] for c in result['calls']) == {'linear': 32, 'ndu': 32}, 'all call records')
    by_path = {row['path']: row for row in complete_manifest['files'].values()}
    for pair in range(32):
        for kind in ['linear', 'ndu']:
            calls = [r for r in result['calls'] if r['ordinals'] == [2 * pair, 2 * pair + 1] and r['kind'] == kind]
            check(len(calls) == 1, 'unique fixed call')
            call = calls[0]
            check(call['first_error'] is None and call['cleanup']['reaped'] and call['cleanup']['returncode'] == 0 and not call['cleanup']['errors'], 'owned child completed')
            for field in ['request', 'response', 'stderr']:
                pin = call[field]
                check(all(by_path[pin['path']][k] == pin[k] for k in ['bytes', 'sha256']), 'retained full raw manifest')
    check([w['ordinal'] for w in result['worlds']] == list(range(64)), 'all fixed TRAIN ordinals')
    native, independent, ndu = [], [], []
    counts = Counter()
    signs = {'linear': Counter(), 'ndu': Counter()}
    for w in result['worlds']:
        a = tuple(map(F, w['independent_root_gain']))
        b = tuple(map(F, w['ndu_independent']['root_gain_exact']))
        n = tuple(F.from_float(w['native_quality']['root_gross_gain'][k]) for k in ['lo', 'hi'])
        check(a[0] <= a[1] and n[0] <= n[1] and b[0] <= b[1], 'ordered value bands')
        check(max(a[0], n[0]) <= min(a[1], n[1]), 'independent and native intersect')
        check(exact_band(w['ndu_native_quality']['root_cost_only_ndu_gain']) == b, 'exact NDU root')
        check(w['actual_changed_actions'] == w['native_quality']['changed_actions'], 'actual actions')
        check(w['states'] == w['ndu_independent']['native_states'] == w['ndu_native_quality']['native_states'], 'native state coverage')
        for key in ['environment_graph_sha256', 'fee_conversion_sha256', 'policy_score_action_words_sha256', 'canonical_augmented_values_sha256']:
            check(w['ndu_independent'][key] == w['ndu_native_quality'][key], 'independent NDU digest ' + key)
        check(w['independent_state_signs']['negative'] == w['native_quality']['certified_negative_states'], 'linear strict-negative agreement')
        check(w['independent_state_signs']['unresolved'] == w['native_quality']['unresolved_states'], 'linear unresolved agreement')
        for field, total in [('all_augmented_states', w['ndu_independent']['augmented_states']), ('zero_cost_states', w['states'])]:
            bins = w['ndu_independent'][field]
            check(bins == w['ndu_native_quality'][field], 'native and independent NDU state counts')
            check(bins['total'] == total and bins['nonnegative'] + bins['strict_negative'] + bins['unresolved'] == total, 'complete NDU sign partition')
        counts.update(states=w['states'], augmented=w['ndu_independent']['augmented_states'], changed=w['actual_changed_actions'],
                      linear_negative=w['independent_state_signs']['negative'], linear_unresolved=w['independent_state_signs']['unresolved'],
                      ndu_negative=w['ndu_independent']['all_augmented_states']['strict_negative'], ndu_unresolved=w['ndu_independent']['all_augmented_states']['unresolved'],
                      zero_cost_negative=w['ndu_independent']['zero_cost_states']['strict_negative'], zero_cost_unresolved=w['ndu_independent']['zero_cost_states']['unresolved'])
        for key, value in [('linear', a), ('ndu', b)]:
            signs[key]['positive' if value[0] > 0 else 'negative' if value[1] < 0 else 'zero' if value == (F(0), F(0)) else 'unresolved'] += 1
        native.append(n)
        independent.append(a)
        ndu.append(b)
    check(counts['states'] == 29215 and counts['augmented'] == 199931, 'complete finite domains')
    check(sum(result['checks'].values()) == result['check_count'], 'counted native qualification checks')
    for key, number in expected.items():
        check(counts[key] == number, 'retained result ' + key)
    means = {}
    for rows, field in [(native, 'native_mean_gain'), (independent, 'independent_mean_gain'), (ndu, 'ndu_mean_gain')]:
        value = tuple(sum((row[j] for row in rows), F()) / 64 for j in range(2))
        check(value == tuple(map(F, result[field])), 'exact uniform 64 mean ' + field)
        means[field] = list(map(str, value))
    check(result['new_draws'] == result['optimizer_calls'] == 0, 'no extra science')
    check(not any(result[k] for k in ['production_adoption', 'fresh64_accessed', 'blind256_accessed', 'candidate_selection_changed']), 'scope boundaries')
    return result, {'counts': dict(counts), 'root_signs': {k: dict(v) for k, v in signs.items()}, 'means_exact': means}


def main():
    start = time.monotonic()
    archive = Archive()
    reconstruction = archive.verify()
    base = archive.read('owner/inputs/trained.json')
    mapping = archive.json('target_map/RESULT.json')
    check(mapping['target_status_counts'] == {'CERTIFIED_INFEASIBLE_REUSED': 1, 'EXACT_PROPOSAL_REQUIRES_NATIVE': 20, 'NUMERICALLY_INFEASIBLE_NOT_PROVEN': 4}, 'complete target map')
    check(mapping['new_optimizer_calls'] == 24 and len(mapping['targets']) == 25 and mapping['inputs_unchanged'], '24 solves plus reused proof')
    eligible = [row for row in mapping['targets'] if row['status'] == 'EXACT_PROPOSAL_REQUIRES_NATIVE']
    check(eligible[0]['index'] == mapping['selected_target_index'] == 1, 'predeclared first exact selection')
    models = {}
    for entry in eligible:
        i = entry['index']
        raw, norms = reconstruct_model(base, archive.json('map_records/patches/%02d.PATCH.json' % i))
        check(sha(raw) == entry['candidate']['sha256'], 'all exact proposals retained')
        check(norms['l1_exact'] == entry['exact_gate']['L1'] and norms['linf_exact'] == entry['exact_gate']['Linf'], 'published exact norms')
        models[str(i)] = norms
    chosen, _ = reconstruct_model(base, archive.json('map_records/patches/01.PATCH.json'))
    check(chosen == archive.read('owner/inputs/candidate.json'), 'same selected model in owner')
    with tempfile.TemporaryDirectory(prefix='joint91-certificate-') as temporary:
        path = Path(temporary) / 'witness.json'
        path.write_bytes(archive.read('fixed_target_certificate/EXACT_WITNESS.json'))
        source = Path(temporary) / 'verify.py'
        source.write_bytes(archive.read('fixed_target_certificate/verify_witness.py'))
        spec = importlib.util.spec_from_file_location('retained_exact_certificate', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        proof = module.verify(path)
    check(proof['status'] == 'EXACT_FIXED_TARGET_INFEASIBLE' and proof['support_rows'] == 99, 'original-delta exact contradiction')
    main_manifest = archive.json('retained/RAW_EVIDENCE_MANIFEST.json')
    native, main_summary = native_summary(archive, 'native/RESULT.json', {'linear_negative': 0, 'linear_unresolved': 0, 'ndu_negative': 0, 'ndu_unresolved': 0, 'changed': 1311}, main_manifest)
    check(native['joint_finite_TRAIN_reference_qualified'] and native['target_actual_action_matched'], 'selected full finite-domain qualification')
    training = archive.json('gradient/RESULT.json')
    check(training['constraint_rows'] == 31797 and training['fixed_comparisons'] == 38212, 'matched constraints')
    check(not training['lp_candidate_or_solution_or_duals_read'] and training['lp_calls'] == training['new_model_calls'] == training['new_draws'] == 0, 'unassisted gradient initialization')
    gradient_manifest = archive.json('gradient_retained/RAW_EVIDENCE_MANIFEST.json')
    gradients = {}
    for method, expectation in [('fista', {'linear_negative': 125, 'linear_unresolved': 28, 'ndu_negative': 625, 'ndu_unresolved': 61}), ('adam', {'linear_negative': 131, 'linear_unresolved': 10, 'ndu_negative': 588, 'ndu_unresolved': 29})]:
        raw, norms = reconstruct_model(base, archive.json('gradient_retained/patches/' + method + '/PATCH.json'))
        fit = training['methods'][method]
        exact = fit['serialized_exact_check']
        check(fit['steps'] == 50000 and fit['initial_displacement_zero'] and not fit['lp_solution_or_candidate_read'], 'fixed gradient run')
        check(norms['l1_exact'] == exact['l1_exact'] and norms['linf_exact'] == exact['linf_exact'], 'gradient exact budget')
        check(exact['budget_exact'] and not exact['final_exact_gate'], 'both failures retained')
        result, summary = native_summary(archive, 'gradient_native/' + method + '/output/RESULT.json', expectation, gradient_manifest)
        check(result['candidate_sha256'] == sha(raw) and result['serialized_margin_violations'] == exact['exact_violations'], 'fixed final serialized model')
        check(not result['value_guards_qualified'] and not result['target_actual_action_matched'], 'actual value gates failed')
        gradients[method] = {**summary, 'norms': norms, 'margin_violations': exact['exact_violations']}
    owner = archive.json('owner/RESULT.json')
    owner_plan = archive.json('owner/PLAN.json')
    readback = archive.json('owner_readback/RESULT.json')
    check(owner['ndu_owner_qualified'] is False and readback['two_fixed_native_transactions_qualified'], 'original false retained and separate readback true')
    check(owner['rpc_count'] == 4 and owner['separate_restore_rpcs'] == readback['new_rpc_calls'] == 0, 'exactly two actual transactions')
    check(len(readback['metadata_differences']) == 21, 'source-derived resource metadata differences')
    for first in [0, 32]:
        label = 'half_%02d_%02d' % (first, first + 31)
        prefix = 'owner_readback/evidence/' + label
        request_raw, intent_raw, completion_raw = [archive.read(prefix + suffix) for suffix in ['.request.json', '.intent.json', '.completion.json']]
        request, intent, completion = map(json.loads, [request_raw, intent_raw, completion_raw])
        response = archive.json(prefix + '.response.json')
        check(response['accepted'] and response['restored_original_bytes'] and response['current_durable_completion'], 'native transaction acceptance and restoration')
        check(response['quality_error'] is None and response['restoration_error'] is None, 'no quality or restore error')
        check(sha(intent_raw) == response['intent_sha256'] == completion['intent_sha256'] and sha(completion_raw) == response['completion_sha256'], 'actual durable journal bytes')
        planned = next(row for row in owner_plan['halves'] if row['start'] == first)
        observed = next(row for row in owner['roundtrips'] if row['label'] == label)
        check(sha(request_raw) == planned['typed_request_sha256'] == observed['request_sha256']
              and len(request_raw) == planned['typed_request_bytes'], 'original typed request byte identity')
        check(response['request_sha256'] == intent['request_sha256'], 'separate canonical Runtime request identity')
        check(intent['candidate_complete_checkpoint_sha256'] == sha(chosen)
              and intent['original_complete_checkpoint_sha256'] == sha(base), 'canonical intent model bindings')
        check(request['checkpoint_json'].encode() == base and request['candidate_checkpoint_json'].encode() == chosen, 'journal models match candidate')
        quality = response['quality']
        check(len(quality['worlds']) == len(request['worlds']) == 32, 'complete predefined half')
        consumed = 0
        for offset, actual in enumerate(quality['worlds']):
            prior = copy.deepcopy(native['worlds'][first + offset]['ndu_native_quality'])
            check(prior['maximum_augmented_states'] == 65536, 'original pair cap')
            expected_cap = min(65536, 131072 - consumed)
            prior['maximum_augmented_states'] = expected_cap
            check(actual == prior, 'all quality fields with exact resource semantics')
            check(actual['augmented_states'] <= expected_cap, 'actual per-world cap')
            consumed += actual['augmented_states']
        check(consumed == (99061 if first == 0 else 100870), 'complete half augmented coverage')
    check(tuple(map(F, owner['exact_uniform_64_world_mean'])) == tuple(map(F, native['ndu_mean_gain'])) == tuple(map(F, readback['mean_exact'])), 'complete owner cohort mean')
    result = {'status': 'PASS', 'checks': CHECKS, 'reconstructed_originals': reconstruction['original_files'],
              'original_bytes': reconstruction['original_bytes'], 'maximum_blob_bytes': reconstruction['maximum_blob_bytes'],
              'exact_target_certificate': proof, 'all_20_models_reconstructed': models,
              'joint91_native_summary': main_summary, 'matched_gradient_summaries': gradients,
              'owner_original_harness_false_preserved': True, 'source_derived_zero_rpc_readback_passed': True,
              'scope': 'Byte reconstruction, retained exact certificate, patches, aggregate values and journal readback only. Raw full graphs, solver runs, and native forwards are not rerun.',
              'new_model_calls': 0, 'new_optimizer_calls': 0, 'new_draws': 0, 'new_rpc_calls': 0,
              'wall_seconds': time.monotonic() - start}
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
