"""Read original native artifacts; never launch a solver, binary, or fixture."""

from fractions import Fraction
import hashlib
import json
from pathlib import Path
import zipfile


ROOT = Path('/workspace/scratch/27970ba03330')
PACKAGE = ROOT / 'runtime-audit/native-peer-conformance-20261214/attempt2'
EXTRACTED = PACKAGE / 'extracted'
REPO = ROOT / 'hepta-private-ci'
FROZEN = REPO / 'research/pft_boundary_solver_20261214/peer_native_compile'
OUT = Path(__file__).resolve().parent
Q = 1 << 24


def h(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def u(value, size=8):
    return value.to_bytes(size, 'big', signed=False)


def s(value, size=8):
    return value.to_bytes(size, 'big', signed=True)


def frame(value):
    raw = value.encode()
    return u(len(raw)) + raw


def vec(values):
    return u(len(values)) + b''.join(s(value) for value in values)


def head_hash(value):
    return h(b'hepta.neuron.cell-head.v1' + frame(value['cell_id'])
             + u(value['generation']) + bytes.fromhex(value['encoder_digest'])
             + u(value['input_width']) + u(value['action_width'])
             + s(value['abstain_threshold_q24']) + vec(value['weights_q24'])
             + vec(value['bias_q24']))


def main():
    manifest = read(PACKAGE / 'validation_bundle_manifest.json')
    run = read(EXTRACTED / 'RUN_MANIFEST.json')
    sources = read(EXTRACTED / 'SOURCE_MANIFEST.json')
    result = read(EXTRACTED / 'conformance-results/results.json')
    actual = read(EXTRACTED / 'conformance-results/baseline.stdout.json')
    request = read(FROZEN / 'fixture/native_input.json')
    expected = read(FROZEN / 'fixture/expected.json')
    head = actual['candidate']
    prior = expected['head_prior']
    checks = {}

    archive = (PACKAGE / 'validation_bundle.zip').read_bytes()
    checks['archive_bytes_sha'] = (len(archive) == manifest['archive']['bytes']
                                     and h(archive) == manifest['archive']['sha256'])
    members = []
    with zipfile.ZipFile(PACKAGE / 'validation_bundle.zip') as z:
        checks['zip_exact_member_names'] = sorted(z.namelist()) == sorted(x['path'] for x in manifest['files'])
        for item in manifest['files']:
            raw = z.read(item['path'])
            ok = (len(raw) == item['bytes'] and h(raw) == item['sha256']
                  and raw == (EXTRACTED / item['path']).read_bytes())
            members.append({'path': item['path'], 'verified': ok})
    checks['26_original_members_verified'] = len(members) == 26 and all(x['verified'] for x in members)
    source_checks = {}
    for name, item in sources['sources'].items():
        if name.endswith('head_ridge_compile.rs'):
            local = FROZEN / 'first_source_snapshot/head_ridge_compile.rs.txt'
        else:
            local = REPO / name
        raw = local.read_bytes()
        source_checks[name] = len(raw) == item['bytes'] and h(raw) == item['sha256']
    checks['all_frozen_sources_inputs_equal_remote_record'] = all(source_checks.values())
    checks['commit_consistent'] = sources['commit'] == run['commit'] == manifest['run']['commit'] == '936a122c9ee85e34fbc6c1125b38578f52d4b198'
    checks['compiled_source_preserved'] = h((EXTRACTED / 'frozen-sources/head_ridge_compile.rs').read_bytes()) == '316cc7994e70c14d5d16658f7e1de222f75492bc0cd94913ce67bb97a8876ce9'
    checks['qualifier_preserved'] = result['source_sha256'] == h((EXTRACTED / 'frozen-sources/native_conformance.py').read_bytes()) == '1191f7dfff4c452622b0297b6ee559bd2cc42d2d4fac1b4cb2faab1bba0ddf07'
    checks['reported_binary_identity_consistent'] = result['binary_sha256'] == run['conformance_binary_sha256'] == '0176139d9085e58df9c29d8fe28bf0114ef9849b8150b5ebd8b64799bc969cec'
    checks['original_25_fixed_checks_true'] = len(result['validation']['checks']) == 25 and all(result['validation']['checks'].values()) and result['passed'] and result['failure'] is None
    checks['all_stages_success'] = all(x['returncode'] == 0 and not x['timed_out'] for x in run['stages'])
    test_text = (EXTRACTED / 'test.stderr.txt').read_text()
    checks['actual_full_crate_summary'] = '327 tests run: 327 passed, 0 skipped' in test_text
    checks['fixed_thresholds_and_no_after_fmt_rerun'] = run['thresholds_or_fixture_changed'] is False and run['tests_repeated_after_fix_fmt'] is False
    checks['format_scope_only_example'] = run['changed_paths'] == ['codex-rs/hepta-neuron/examples/head_ridge_compile.rs']

    for name, filename in [('baseline', 'native_input.json'), ('bad_gram', 'bad_gram_input.json'), ('zero_budget', 'zero_budget_input.json')]:
        record = result['runs'][name]
        checks[name + '_raw_bytes'] = (
            record['input_sha256'] == h((FROZEN / 'fixture' / filename).read_bytes())
            and record['stdout_sha256'] == h((EXTRACTED / 'conformance-results' / (name + '.stdout.json')).read_bytes())
            and record['stderr_sha256'] == h((EXTRACTED / 'conformance-results' / (name + '.stderr.txt')).read_bytes()))
    checks['baseline_exit'] = result['runs']['baseline']['returncode'] == 0
    checks['bad_gram_rejection'] = result['runs']['bad_gram']['returncode'] != 0 and 'row witness does not equal' in (EXTRACTED / 'conformance-results/bad_gram.stderr.txt').read_text()
    checks['zero_budget_rejection'] = result['runs']['zero_budget']['returncode'] != 0 and 'TrustRegion' in (EXTRACTED / 'conformance-results/zero_budget.stderr.txt').read_text()

    n, width, actions = len(request['canonical_rows']), 9, request['contract']['action_ids']
    rows = [r['features_q24'] + [Q] for r in request['canonical_rows']]
    targets = [r['targets_q24'] for r in request['canonical_rows']]
    ids = [r['sample_id'] for r in request['canonical_rows']]
    gram = [[sum(row[i]*row[j] for row in rows) for j in range(width)] for i in range(width)]
    rhs = [[sum(row[i]*target[a] for row, target in zip(rows, targets)) for i in range(width)] for a in range(3)]
    checks['integer_row_witness_gram_rhs'] = [str(x) for row in gram for x in row] == actual['gram_q48_decimal'] == request['expected_statistics']['gram_q48_decimal'] and [str(x) for row in rhs for x in row] == actual['rhs_q48_decimal'] == request['expected_statistics']['rhs_q48_decimal']
    checks['row_count_ids_and_word_bounds'] = n == actual['sample_count'] == 768 == len(set(ids)) and all(abs(x) <= 8*Q for row in rows+targets for x in row)
    checks['request_and_provenance_binding'] = actual['request_sha256'] == expected['request_sha256'] == h((FROZEN / 'fixture/native_input.json').read_bytes()) and actual['provenance'] == request['provenance']
    input_manifest = read(FROZEN / 'INPUT_MANIFEST.json')
    checks['all_actual_source_bytes'] = all(h((FROZEN / 'inputs' / name).read_bytes()) == item['sha256'] and len((FROZEN / 'inputs' / name).read_bytes()) == item['bytes'] for name, item in input_manifest['files'].items())
    c = request['contract']
    objective = h(b'hepta.head-ridge.mean-square.proximal.bias-regularized.v1\0' + u(request['config']['regularization_q24'], 4))
    b = b'hepta.head-ridge.prior.q24.v1\0' + frame(prior['cell_id']) + bytes.fromhex(prior['encoder_digest']) + u(prior['generation']) + u(8) + u(3)
    for a in sorted(range(3), key=lambda i: actions[i]):
        b += frame(actions[a]) + b''.join(s(x) for x in prior['weights_q24'][8*a:8*(a+1)]) + s(prior['bias_q24'][a])
    b += b''.join(s(x) for x in prior['weights_q24'][24:] + prior['bias_q24'][3:]) + s(prior['abstain_threshold_q24'])
    prior_id = h(b)
    pins = [c[k] for k in ['encoder_digest', 'feature_schema_digest', 'normalization_digest', 'target_units_digest']] + [objective, prior_id]
    contract = h(b'hepta.head-learning.q24.unit-weight.bias-one.v1\0' + b''.join(bytes.fromhex(x) for x in pins) + u(c['generation']) + u(c['feature_width']) + u(len(actions)) + b''.join(frame(x) for x in actions))
    statistics = h(b'hepta.head-learning.statistics.q48.v1\0' + bytes.fromhex(contract) + u(n) + b''.join(bytes.fromhex(x) for x in sorted(ids)) + b''.join(s(x, 16) for row in gram+rhs for x in row))
    checks['independent_native_digest_framing'] = all(actual[k] == expected[k] == value for k, value in [('objective_digest', objective), ('prior_digest', prior_id), ('contract_digest', contract), ('statistics_digest', statistics)]) and head_hash(prior) == actual['source_head_digest'] == prior['head_digest'] and head_hash(head) == head['head_digest']
    checks['identity_and_extras_preserved'] = all(head[k] == prior[k] for k in ['cell_id', 'generation', 'encoder_digest', 'input_width', 'action_width', 'abstain_threshold_q24']) and head['weights_q24'][24:] == prior['weights_q24'][24:] and head['bias_q24'][3:] == prior['bias_q24'][3:]
    checks['candidate_range_shape'] = len(head['weights_q24']) == 40 and len(head['bias_q24']) == 5 and all(abs(x) <= 8*Q for x in head['weights_q24']+head['bias_q24'])

    d = n*request['config']['regularization_q24']*Q
    exact = [[Fraction(v)*Q for v in row] for row in expected['exact_weights']]
    margins = [gram[i][i]-sum(abs(gram[i][j]) for j in range(width) if i != j) for i in range(width)]
    checks['exact_hessian_positive_lower_bound'] = min(margins) > 0 and d == 48*Q*Q
    action_records, delta = [], 0
    for a, name in enumerate(actions):
        p = head['weights_q24'][8*a:8*(a+1)] + [head['bias_q24'][a]]
        p0 = prior['weights_q24'][8*a:8*(a+1)] + [prior['bias_q24'][a]]
        res = [sum(gram[i][j]*p[j] for j in range(width)) + d*(p[i]-p0[i]) - Q*rhs[a][i] for i in range(width)]
        normal = [sum(gram[i][j]*exact[j][a] for j in range(width)) + d*(exact[i][a]-p0[i]) - Q*rhs[a][i] for i in range(width)]
        bound = (width*max(map(abs, res)) + d-1)//d
        error_squared = sum((p[i]-exact[i][a])**2 for i in range(width))
        action_records.append({'action': name, 'exact_normal_equations_zero': all(x == 0 for x in normal), 'residuals_q72': list(map(str, res)), 'residual_max_q72': str(max(map(abs, res))), 'error_upper_q24': bound, 'exact_parameter_word_error_squared': str(error_squared), 'strict_error_below_one_word': error_squared < 1, 'within_error_bound': error_squared <= bound*bound})
        delta += sum((x-y)**2 for x, y in zip(p, p0))
    checks['independent_exact_optimum_equations'] = all(x['exact_normal_equations_zero'] for x in action_records)
    checks['independent_exact_parameter_error'] = all(x['within_error_bound'] for x in action_records)
    max_res = max(int(x['residual_max_q72']) for x in action_records)
    max_bound = max(x['error_upper_q24'] for x in action_records)
    checks['independent_residual_bound_and_budget'] = str(max_res) == actual['maximum_normal_residual_q72_decimal'] == result['validation']['maximum_normal_residual_q72'] and str(max_bound) == actual['per_action_error_upper_q24_decimal'] == result['validation']['per_action_error_upper_q24'] and max_bound <= request['config']['maximum_per_action_error_q24'] == 256
    checks['independent_delta_and_budget'] = str(delta) == actual['delta_squared_q48_decimal'] == result['validation']['delta_squared_q48'] and delta <= int(request['config']['maximum_delta_squared_q48_decimal']) == 4*Q*Q
    probes = []
    for p in request['synthetic_identity_probes']:
        features = p['features_q24']
        raw_scores = [sum(x*y for x, y in zip(features, head['weights_q24'][r*8:(r+1)*8])) + Q*head['bias_q24'][r] for r in range(5)]
        scores = [(abs(x)//Q)*(1 if x >= 0 else -1) for x in raw_scores]
        if max(map(abs, scores)) > 8*Q or scores[-1] < 0:
            output = {'status': 'rejected', 'error': 'OutputRangeViolation'}
        else:
            abstain = scores[-1] > head['abstain_threshold_q24']
            input_id = h(b'hepta.neuron.shared-encoder.input.q24.v1' + vec(features))
            feature_id = h(b'hepta.neuron.shared-encoder.feature.q24.v1' + vec(features))
            action_id = h(b'hepta.neuron.cell-head.action.v1' + frame(head['cell_id']) + u(head['generation']) + bytes.fromhex(head['encoder_digest']) + bytes.fromhex(head['head_digest']) + bytes.fromhex(input_id) + bytes.fromhex(feature_id) + vec(scores[:3]) + s(scores[3]) + s(scores[4]) + bytes([abstain]))
            output = {'status': 'evaluated', 'action_logits_q24': scores[:3], 'value_q24': scores[3], 'uncertainty_q24': scores[4], 'abstain': abstain, 'action_digest': action_id}
        probes.append({'request_id': p['request_id'], 'output': output})
    checks['seven_consumer_outputs_and_digests'] = probes == actual['synthetic_identity_probes']
    checks['six_pass_one_broad_domain_rejection'] = sum(p['output']['status'] == 'evaluated' for p in probes) == 6 and probes[-1]['output'] == {'status': 'rejected', 'error': 'OutputRangeViolation'}
    checks['candidate_not_installed'] = actual['head_installed'] is False and actual['action_execution_allowed'] is False

    report = {'schema': 'hepta.native-peer.independent-readback.v1', 'passed': all(checks.values()), 'checks': checks, 'check_count': len(checks), 'archive_sha256': h(archive), 'results_sha256': h((EXTRACTED / 'conformance-results/results.json').read_bytes()), 'baseline_output_sha256': h((EXTRACTED / 'conformance-results/baseline.stdout.json').read_bytes()), 'source_commit': sources['commit'], 'actual_compiled_example_sha256': '316cc7994e70c14d5d16658f7e1de222f75492bc0cd94913ce67bb97a8876ce9', 'recorded_binary_sha256': result['binary_sha256'], 'binary_bytes_returned': False, 'member_checks': members, 'source_checks': source_checks, 'action_records': action_records, 'delta_squared_q48': str(delta), 'normal_residual_max_q72': str(max_res), 'error_upper_q24': max_bound, 'minimum_gram_margin_q48': str(min(margins)), 'scope': 'Read original recorded bytes and independently recompute integer/Fraction/hash relations; no solver/binary/fixture execution; full synthetic row witnesses were available on validation host; no statistics-only import, real encoder validation, deployment or quality claim.', 'source_sha256': h(Path(__file__).read_bytes())}
    target = OUT / 'READBACK.first.json'
    with target.open('x') as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write('\n')
    print(json.dumps({'passed': report['passed'], 'checks': len(checks), 'failed': [k for k, v in checks.items() if not v], 'path': str(target), 'action_errors_squared': [x['exact_parameter_word_error_squared'] for x in action_records], 'error_upper_q24': max_bound, 'delta_squared_q48': str(delta)}, ensure_ascii=False, indent=2))
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
