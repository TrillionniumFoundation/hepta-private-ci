"""Offline exact archival, parameter, proof, aggregate and journal verification."""
from collections import Counter
import copy
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import struct
import time

from reconstruct_artifacts import Archive

COUNT = 0
TRAINED = '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
REFERENCE = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
T61 = 'b30172388ef98765eb05e4859b71cb851086a91ded18acaacc225280c1f8f921'
DELTA, EPSILON = F(1, 2**20), F(1, 2**35)


def ck(ok, label):
    global COUNT
    COUNT += 1
    if not ok:
        raise AssertionError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def enc(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def payload(model):
    n = model['network']
    values = sum(n['w1'], []) + n['b1'] + sum(n['w2'], []) + n['b2']
    ck(len(values) == 4324, 'actual payload length')
    return [struct.pack('<d', value) for value in values]


def qvector(model):
    return [F(value) for head in range(3) for value in model['network']['w2'][head] + [model['network']['b2'][head]]]


def unhex(raw):
    data = bytes.fromhex(raw)
    ck(len(data) % 8 == 0, 'F64 word extent')
    return [F(value[0]) for value in struct.iter_unpack('<d', data)]


def rational_word(word):
    n, d, exponent = int(word['numerator_hex'], 16), word['denominator_u64'], word['binary_exponent']
    ck(type(d) is int and d > 0 and type(exponent) is int, 'exact native scalar')
    return F(n << max(0, exponent), d << max(0, -exponent))


def band(value):
    return [rational_word(value[k]) for k in ('lo', 'hi')]


def reconstruct_model(original_raw, patch):
    ck(sha(original_raw) == patch['original']['sha256'] == TRAINED, 'patch baseline')
    original = json.loads(original_raw)
    model, old = copy.deepcopy(original), payload(original)
    indices, increments = [], []
    for item in patch['changes']:
        index, head, coordinate = (item[k] for k in ('payload_word_index', 'head', 'coordinate'))
        ck(index in set(range(4128, 4272)) | {4320, 4321, 4322}, '147-word Q allowlist')
        ck(item['before_f64le'] == old[index].hex(), 'exact original word')
        word = bytes.fromhex(item['after_f64le'])
        value = struct.unpack('<d', word)[0]
        ck(word != old[index], 'actual changed word')
        if index < 4272:
            ck((head, coordinate) == divmod(index - 4128, 48), 'weight coordinate map')
            model['network']['w2'][head][coordinate] = value
        else:
            ck((head, coordinate) == (index - 4320, 48), 'bias coordinate map')
            model['network']['b2'][head] = value
        indices.append(index)
        increments.append(abs(F(value) - F(struct.unpack('<d', old[index])[0])))
    ck(len(indices) == len(set(indices)) == patch['changed_words'], 'unique changed words')
    new = payload(model)
    ck(all(new[i] == old[i] for i in range(4324) if i not in indices), 'protected payload words')
    raw = enc(model)
    ck(len(raw) == patch['candidate']['bytes'] and sha(raw) == patch['candidate']['sha256'] == patch['full_reconstruction_sha256'], 'exact full candidate JSON')
    l1, linf = sum(increments, F(0)), max(increments, default=F(0))
    ck(l1 == F(patch['l1_exact']) <= 128 and linf == F(patch['linf_exact']) <= 16, 'exact original budgets')
    return model


def action_row(description, context, old_q):
    h = unhex(context['hidden_f64le']) + [F(1)]
    native = unhex(context.get('native_scores_f64le', context.get('scores_f64le')))
    ck(len(h) == 49 and len(native) == 6, 'support context dimensions')
    coefficients = {}
    winner, opponent = description['winner'], description['opponent']
    def value(action):
        if action in (1, 2, 3):
            start = 49 * (action - 1)
            return sum((old_q[start + i] * v for i, v in enumerate(h)), F(0))
        return native[action]
    for action, sign in [(winner, -1), (opponent, 1)]:
        if action in (1, 2, 3):
            start = 49 * (action - 1)
            for i, v in enumerate(h):
                coefficients[start + i] = coefficients.get(start + i, F(0)) + sign * v
    coefficients = {i: v for i, v in coefficients.items() if v}
    count = int(winner in (1, 2, 3)) + int(opponent in (1, 2, 3))
    return coefficients, value(winner) - value(opponent) - DELTA - count * EPSILON


def negative_witness(archive, index, original):
    name = 'compiler/output/%02d.EXACT_WITNESS.json.gz' % index
    w = json.loads(gzip.decompress(archive.read(name)))
    old_q = qvector(original)
    ck(unhex(w['old_q_f64le']) == old_q, 'negative witness trained words')
    ck(F(w['original_delta']) == DELTA and F(w['epsilon']) == EPSILON and len(w['rows']) == 99, 'negative witness fixed domain')
    transpose, rhs, total = [F(0)] * 294, F(0), F(0)
    indices = []
    for row in w['rows']:
        ck(0 <= row['index'] < w['action_count'], 'negative support is an action row')
        y = F(row['weight'])
        ck(y > 0, 'nonnegative Farkas multiplier')
        description = row['description']
        a, b = action_row(description, w['contexts'][str(description['state'])], old_q)
        ck(a == {int(i): F(v) for i, v in row['coefficients'].items()} and b == F(row['original_rhs']), 'original-margin witness row reconstruction')
        for i, v in a.items():
            transpose[i] += y * v
        rhs += y * b
        total += y
        indices.append(row['index'])
    ck(len(set(indices)) == 99 and transpose == list(map(F, w['transpose_times_dual'])), 'complete distinct support transpose')
    lower, upper = list(map(F, w['lower'])), list(map(F, w['upper']))
    ck(lower == [F(-16)] * 147 + [F(0)] * 147 and upper == [F(16)] * 294, 'original 294-dimensional box')
    minimum = sum((min(a * lo, a * hi) for a, lo, hi in zip(transpose, lower, upper)), F(0))
    contradiction = minimum - rhs
    ck(contradiction == F(w['contradiction']) > 0 and minimum == F(w['minimum_on_box']) and rhs == F(w['weighted_rhs']) and total == F(w['sum_weights']), 'exact strictly positive box contradiction')
    return {'target_index': index, 'support_rows': 99, 'exact_contradiction': str(contradiction)}


def l1_bound(archive, original, candidate):
    cert = archive.json('l1/output/EXACT_CERTIFICATE.json')
    raw = archive.read('l1/output/RETAINED_MARGINALS.f64le')
    ck(len(raw) == 35173 * 8 and sha(raw) == cert['retained_marginal_words']['sha256'], 'complete retained dual vector')
    marginals = [F(value[0]) for value in struct.iter_unpack('<d', raw)]
    ys = [min(F(0), value) for value in marginals]
    support = {r['index']: r for r in cert['support_rows']}
    ck(set(support) == {i for i, y in enumerate(ys) if y}, 'all nonzero clipped multipliers retained')
    old_q, new_q = qvector(original), qvector(candidate)
    ck(old_q == unhex(cert['old_q_f64le']) and new_q == unhex(cert['candidate_q_f64le']), 'full model to L1 certificate words')
    d = [new - old for old, new in zip(old_q, new_q)]
    x = d + list(map(abs, d))
    transpose, rhs = [F(0)] * 294, F(0)
    for index, row in support.items():
        y = ys[index]
        ck(y == F(row['dual']) and row['marginal_f64le'] == raw[8 * index:8 * (index + 1)].hex(), 'original retained multiplier bits')
        a = {int(i): unhex(v)[0] for i, v in row['coefficients_f64le']}
        b = F(row['original_rhs'])
        if index < 34878:
            desc = row['description']
            expected_a, expected_b = action_row(desc, cert['contexts'][str(desc['state'])], old_q)
            ck((a, b) == (expected_a, expected_b), 'original delta L1 action reconstruction')
        else:
            j = index - 34878
            if j < 294:
                coordinate, sign = j // 2, 1 if j % 2 == 0 else -1
                expected = {coordinate: F(sign), coordinate + 147: F(-1)}
                ck(a == expected and b == 0, 'absolute-value epigraph row')
            else:
                ck(j == 294 and a == {k: F(1) for k in range(147, 294)} and b == 128, 'L1 budget row')
        ck(sum((x[i] * v for i, v in a.items()), F(0)) <= b, 'serialized candidate support feasibility')
        for i, v in a.items():
            transpose[i] += y * v
        rhs += y * b
    residual = [F(i >= 147) - value for i, value in enumerate(transpose)]
    ck(transpose == list(map(F, cert['transpose_times_dual'])) and residual == list(map(F, cert['residual'])), 'exact dual transpose and residual')
    box = -16 * sum(map(abs, residual[:147]), F(0))
    simplex = 128 * min(F(0), min(residual[147:]))
    lower = max(F(0), rhs + box + simplex)
    upper = sum(map(abs, d), F(0))
    expected = {'rhs_term': rhs, 'increment_box_correction': box, 'auxiliary_simplex_correction': simplex,
                'raw_lower': rhs + box + simplex, 'nonnegative_lower': lower, 'upper': upper,
                'gap': upper - lower, 'relative_gap': (upper - lower) / upper}
    ck(lower <= upper and all(F(cert['bound'][k]) == v for k, v in expected.items()), 'exact residual-corrected weak duality gap')
    report = archive.json('l1/output/RESULT.json')
    ck(report['negative_certificate_source_contexts_verified'] == 302 and report['negative_certificate_source_slice_readback_completed'], 'separately retained actual-source context qualification')
    return {key: str(value) for key, value in expected.items()}


def native_result(archive, name, inventory, expected_candidate):
    d = archive.json(name)
    ck(d['status'] == 'COMPARISON_COMPLETED' and d['inputs_unchanged'], 'complete unchanged native comparison')
    ck(d['candidate_sha256'] == expected_candidate and d['original_sha256'] == TRAINED and d['environment_reference_sha256'] == REFERENCE, 'fixed model and law')
    ck(d['native_model_calls'] == 64 and d['linear_model_calls'] == d['ndu_model_calls'] == 32, 'exact complete call budget')
    ck([w['ordinal'] for w in d['worlds']] == list(range(64)), 'complete fixed TRAIN order')
    for kind in ['linear', 'ndu']:
        calls = [c for c in d['calls'] if c['kind'] == kind]
        ck([c['ordinals'] for c in calls] == [[i, i + 1] for i in range(0, 64, 2)], 'complete pair order')
        for call in calls:
            ck(call['first_error'] is None and call['cleanup']['reaped'] and call['cleanup']['returncode'] == 0, 'actual completed child')
            for field in ['request', 'response', 'stderr']:
                pin = call[field]
                ck(all(inventory[pin['path']][k] == pin[k] for k in ['bytes', 'sha256']), 'complete original stream manifest')
    means = {k: [F(0), F(0)] for k in ['native', 'independent', 'ndu']}
    counts, signs = Counter(), Counter()
    for w in d['worlds']:
        linear, independent = w['native_quality'], w['ndu_independent']
        cost = w['ndu_native_quality']
        a = list(map(F, w['independent_root_gain']))
        n = [F(linear['root_gross_gain'][k]) for k in ('lo', 'hi')]
        z = list(map(F, independent['root_gain_exact']))
        ck(n[0] <= a[0] <= a[1] <= n[1] and z == band(cost['root_cost_only_ndu_gain']), 'exact independent and native intervals')
        for k, values in [('native', n), ('independent', a), ('ndu', z)]:
            means[k] = [means[k][j] + values[j] / 64 for j in (0, 1)]
        ck(w['states'] == linear['states_checked'] == cost['native_states'] == independent['native_states'], 'complete world states')
        ck(linear['public_sha256'] == cost['public_sha256'] == w['public_sha256'], 'same schedule')
        for key in ['canonical_comparison_knots_sha256', 'canonical_comparison_values_sha256', 'canonical_query_domain_sha256',
                    'canonical_query_values_sha256', 'canonical_suffix_terms_sha256', 'comparison_knots', 'evaluation_queries',
                    'all_comparison_knots', 'zero_cost_states']:
            ck(cost[key] == independent[key], 'independent all-cost digest or count')
        ck(linear['changed_actions'] == w['actual_changed_actions'], 'same action change count')
        counts.update(states=w['states'], changes=w['actual_changed_actions'], knots=cost['comparison_knots'], queries=cost['evaluation_queries'],
                      linear_negative=linear['certified_negative_states'], linear_unresolved=linear['unresolved_states'],
                      cost_negative=cost['all_comparison_knots']['strict_negative'], cost_unresolved=cost['all_comparison_knots']['unresolved'])
        signs['positive' if z[0] > 0 else 'negative' if z[1] < 0 else 'zero' if z == [F(0), F(0)] else 'unresolved'] += 1
    for key, values in means.items():
        ck(values == list(map(F, d[key + '_mean_gain'])), 'exact cohort mean ' + key)
    ck(counts['states'] == 29215 and counts['knots'] == d['ndu_comparison_knots'] and counts['queries'] == d['ndu_evaluation_queries'], 'full aggregate domains')
    ck(counts['linear_negative'] == d['native_negative_states'] and counts['linear_unresolved'] == d['native_unresolved_states'], 'linear rejection counts')
    ck(counts['cost_negative'] == d['ndu_negative_knots'] and counts['cost_unresolved'] == d['ndu_unresolved_knots'], 'all-cost rejection counts')
    ck(sum(d['checks'].values()) == d['check_count'], 'retained check count')
    expected = expected_candidate == T61
    ck(d['joint_all_cost_TRAIN_reference_qualified'] == expected and d['all_nonnegative_real_costs_certified'] == expected, 'positive and negative qualification retained')
    ck(not any(d[k] for k in ['fresh64_accessed', 'blind256_accessed', 'production_adoption']), 'training and isolated adoption scope')
    return d, {'candidate_sha256': expected_candidate, 'counts': dict(counts), 'ndu_root_signs': dict(signs),
               'means': {k: list(map(str, v)) for k, v in means.items()}, 'qualified': expected}


def top_raw(raw, wanted):
    text, position, found, seen = raw.decode(), 1, None, set()
    decoder = json.JSONDecoder()
    ck(text.startswith('{'), 'semantic JSON object')
    while True:
        while text[position].isspace():
            position += 1
        if text[position] == '}':
            break
        key, position = decoder.raw_decode(text, position)
        ck(isinstance(key, str) and key not in seen, 'unique semantic JSON key')
        seen.add(key)
        while text[position].isspace():
            position += 1
        ck(text[position] == ':', 'semantic JSON separator')
        position += 1
        while text[position].isspace():
            position += 1
        start = position
        _, position = decoder.raw_decode(text, position)
        if key == wanted:
            found = text[start:position].encode()
        while text[position].isspace():
            position += 1
        if text[position] == '}':
            break
        ck(text[position] == ',', 'semantic JSON member separator')
        position += 1
    ck(found is not None, 'semantic member present')
    return found


def owner_result(archive, native):
    o = archive.json('owner/RESULT.json')
    response = archive.json('retained/output/owner_records/ROUNDTRIP_RESPONSE.json')
    ck(o['all_cost_owner_qualified'] and o['whole_artifact_inverse_verified'] and o['rpc_count'] == 3, 'one actual qualified owner transaction')
    ck(len(o['checks']) == 249 and all(c['passed'] for c in o['checks']), '249 actual owner checks')
    ck(o['quality'] == response['quality'] and response['accepted'] and response['restored_original_bytes'], 'actual owner result and restoration')
    quality = copy.deepcopy(o['quality']['worlds'])
    ck(len(quality) == 64, 'all 64 owner worlds')
    consumed = 0
    for i, (w, old) in enumerate(zip(quality, native['worlds'])):
        prior = copy.deepcopy(old['ndu_native_quality'])
        pair_consumed = 0 if i % 2 == 0 else native['worlds'][i - 1]['ndu_native_quality']['evaluation_queries']
        ck(prior['maximum_evaluation_queries'] == min(65536, 131072 - pair_consumed), 'original pair resource metadata')
        prior['maximum_evaluation_queries'] = min(65536, 131072 - consumed)
        ck(prior == w and w['evaluation_queries'] <= prior['maximum_evaluation_queries'], 'complete world quality with exact cohort cap mapping')
        consumed += w['evaluation_queries']
    ck(consumed == 102301 and o['exact_uniform_64_world_mean'] == native['ndu_mean_gain'], 'same complete NDU objective')
    intent_raw = archive.read('retained/output/owner_records/INTENT.json')
    completion_raw = archive.read('retained/output/owner_records/COMPLETION.json')
    ck(sha(intent_raw) == o['intent_sha256'] == response['intent_sha256'] and sha(completion_raw) == o['completion_sha256'] == response['completion_sha256'], 'actual journal record bytes')
    intent, completion = json.loads(intent_raw), json.loads(completion_raw)
    ck(o['journal_id'] == completion['journal_id'] == 'wgj1_' + sha(intent_raw), 'content-addressed journal')
    ck(sha(top_raw(completion_raw, 'semantic_result')) == o['semantic_sha256'] == response['semantic_sha256'], 'actual serialized semantic bytes')
    ck(intent['request_sha256'] == response['request_sha256'] == o['request_sha256_native_typed'], 'native typed canonical request domain')
    caller = archive.read('retained/output/owner_records/CALLER_REQUEST.json')
    ck(sha(caller) == o['request_sha256_caller_json'], 'separate transport request domain')
    for key in ['quality', 'candidate', 'restoration', 'accepted', 'outcome', 'restored_original_bytes']:
        ck(completion['semantic_result'][key] == response[key], 'durable completion semantics')
    ck(not any(o[k] for k in ['active_model_modified', 'incumbent_adoption', 'production_eligible']), 'no live adoption')
    return {'all_cost_owner_qualified': True, 'rpc_count': 3, 'checks_as_executed': 249,
            'whole_inverse_as_observed': True, 'offline_remote_artifact_read_repeated': False}


def main():
    started = time.perf_counter()
    archive = Archive()
    reconstruction = archive.verify()
    original_raw = archive.read('owner/inputs/trained.json')
    original = json.loads(original_raw)
    models, patches = {}, []
    for name in sorted(archive.originals):
        if name.startswith('retained/output/patches/'):
            patch = archive.json(name)
            model = reconstruct_model(original_raw, patch)
            models[patch['candidate']['sha256']] = model
            patches.append({'name': name, 'candidate_sha256': patch['candidate']['sha256'], 'changed_words': patch['changed_words']})
    ck(len(patches) == 16, 'all 14 direct proposals and two fixed gradient candidates')
    menu = archive.json('compiler/output/RESULT.json')
    ck(menu['candidate_optimizer_calls'] == 19 and menu['certificate_optimizer_calls'] == 5 and menu['selected_target_index'] == 2, 'full original target search cost')
    ck(Counter(t['status'] for t in menu['targets']) == {'EXCLUDED_NON_SUBMIT_TARGET': 6, 'EXACT_FIXED_TARGET_INFEASIBLE': 5, 'EXACT_PROPOSAL_REQUIRES_NATIVE': 14}, 'all frozen target outcomes')
    ck(menu['selected_candidate']['sha256'] == T61, 'first fixed exact candidate')
    negative = [negative_witness(archive, i, original) for i in [1, 13, 14, 16, 20]]
    bound = l1_bound(archive, original, models[T61])
    raw_manifest = archive.json('retained/output/RAW_EVIDENCE_MANIFEST.json')
    inventory = {r['path']: r for r in raw_manifest['records']}
    ck(len(inventory) == raw_manifest['files'] == 1014 and sum(r['bytes'] for r in inventory.values()) == raw_manifest['bytes'] == 444644043, 'complete preserved raw inventory')
    summaries = []
    direct = None
    for name, digest in [('native/RESULT.json', T61),
                         ('gradient_native/fista/output/RESULT.json', 'cbc9a07739bb1d9a78a8f1808811f9fedca98b0ffe6807db601bb19a6870cc6c'),
                         ('gradient_native/adam/output/RESULT.json', '17dfe3061bd66413f710f05a1a7d2effad50a95aec4758c85b95f08710e9cfb3')]:
        data, summary = native_result(archive, name, inventory, digest)
        summaries.append(summary)
        if digest == T61:
            direct = data
    owner = owner_result(archive, direct)
    for name in ['independent/negative_certificates/RESULT.json', 'independent/three_native_results/RESULT.json', 'independent/l1/RESULT.json']:
        ck(archive.json(name)['status'] == 'PASS', 'retained independent audit pass')
    report = {'schema': 'hepta.terminal61.portable-verification.v1', 'status': 'PASS', 'checks': COUNT,
              'elapsed_seconds': time.perf_counter() - started, 'reconstructed_original_files': reconstruction['original_files'],
              'reconstructed_original_bytes': reconstruction['original_bytes'], 'patches': patches, 'negative_certificates': negative,
              'l1_bound': bound, 'native': summaries, 'owner': owner, 'raw_stream_bytes_redownloaded': 0,
              'model_calls': 0, 'optimizer_calls': 0, 'entropy_draws': 0,
              'scope': 'Exact retained bytes/patches/support algebra and compact aggregation. Does not repeat full forward/DP or remote artifact readback; those executions remain separately pinned.'}
    print(json.dumps(report, sort_keys=True, separators=(',', ':')))


if __name__ == '__main__':
    main()
