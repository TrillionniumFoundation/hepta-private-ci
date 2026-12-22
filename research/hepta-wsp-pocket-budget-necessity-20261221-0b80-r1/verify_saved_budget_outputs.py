"""Independent saved-byte/rational identity checks; no square-root evaluation.

Does not import or run the scientific module, decode X/W/anchors, or fit/run a model.
"""
from pathlib import Path
from fractions import Fraction
import argparse
import csv
import hashlib
import json
import time

PROFILES = ('fixed_rows_0_3', 'any_at_most_four_rows', 'all_768_rows_relaxation')
UNIT = Fraction(1, 1 << 128)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def f(v):
    return Fraction(int(v['numerator_hex'], 16), int(v['denominator_hex'], 16))

def read_json(path):
    return json.loads(path.read_bytes())

def ceil_check(root, radicand, counts):
    assert root >= 0 and radicand >= 0
    assert (root / UNIT).denominator == 1
    assert root ** 2 >= radicand
    assert root == 0 or (root - UNIT) ** 2 < radicand
    counts['saved_square_enclosure_checks'] += 1

def floor_check(root, radicand, counts):
    assert root >= 0 and radicand >= 0
    assert (root / UNIT).denominator == 1
    assert root ** 2 <= radicand < (root + UNIT) ** 2
    counts['saved_square_enclosure_checks'] += 1

def decode_tool(r):
    return r.get('structuredContent') or json.loads(next(v['text'] for v in r['content'] if v['type'] == 'text'))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--recovery', type=Path, required=True)
    ap.add_argument('--old-input-root', type=Path, required=True)
    ap.add_argument('--protocol', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    args = ap.parse_args()
    start, cpu = time.monotonic(), time.process_time()
    pbytes = args.protocol.read_bytes()
    assert digest(pbytes) == '9e40a0304b7c6edbc214befe027a472ae1041c63c5eea3ea4320128fa35a490e'
    p = json.loads(pbytes)
    counts = {'saved_square_enclosure_checks': 0, 'profile_pair_checks': 0,
              'source_rows_checked': 0, 'new_square_root_evaluations': 0,
              'new_X_W_anchor_decodes': 0, 'new_model_or_fit_calls': 0,
              'scientific_module_imports_or_executions': 0}
    inputs = {}
    for rec in p['input_files']:
        raw = (args.old_input_root / rec['path']).read_bytes()
        assert len(raw) == rec['bytes'] and digest(raw) == rec['sha256']
        inputs[rec['path']] = json.loads(raw)
    assert len(inputs) == 3 and sum(v['bytes'] for v in p['input_files']) == p['input_bytes'] == 1903896
    matched = [v for v in inputs['OUTPUT_MANIFEST.json'] if v['path'] in ('RESULT.json', 'DETAILED_BOUNDS.private.json')]
    assert len(matched) == 2 and len({v['path'] for v in matched}) == 2
    for rec in matched:
        assert rec == next(v for v in p['input_files'] if v['path'] == rec['path'])
    outroot = args.recovery / 'output'
    manifest_bytes = (outroot / 'OUTPUT_MANIFEST.json').read_bytes()
    assert digest(manifest_bytes) == '01472442986530de5f0df76e24828d00fc9697fcf2c0c332decaf978abc31994'
    manifest = json.loads(manifest_bytes)
    assert [v['path'] for v in manifest] == ['RESULT.json', 'DETAIL.json']
    for rec in manifest:
        raw = (outroot / rec['path']).read_bytes()
        assert len(raw) == rec['bytes'] and digest(raw) == rec['sha256']
    r, d = read_json(outroot / 'RESULT.json'), read_json(outroot / 'DETAIL.json')
    original_stdout = read_json(args.recovery / 'ORIGINAL_STDOUT.log')
    assert original_stdout['result'] == r
    assert original_stdout['terminal']['output_manifest_sha256'] == digest(manifest_bytes)
    assert original_stdout['terminal']['aggregate_artifact_bytes'] == sum(v['bytes'] for v in manifest) + len(manifest_bytes)
    assert (args.recovery / 'ORIGINAL_STDERR.log').read_bytes() == b''
    status = decode_tool(read_json(args.recovery / 'H_TOOL_RESPONSES.json')['actual_durable_status'])
    assert status['exit_code'] == 0 and status['output_complete'] and status['output_durable']
    assert not status['timed_out'] and not status['automatic_retry']
    assert r['source_sha256'] == p['source_sha256'] and r['protocol_sha256'] == digest(pbytes)
    assert r['status'] == 'SAVED_COEFFICIENT_BUDGET_NECESSITY_COMPLETE'
    old = inputs['DETAILED_BOUNDS.private.json']
    b = old['budgets']
    N = sum(f(x) for x in b['parent_squared'].values())
    c2 = f(b['current_delta_squared']['act_head.2'])
    r12, r32 = f(b['W1_radius_squared']), f(b['W3_radius_squared'])
    G = f(b['joint_remaining_squared_after_fixed_current_ACT'])
    assert r12 == f(b['parent_squared']['scorer.1']) / 40000
    assert r32 == f(b['parent_squared']['scorer.3']) / 40000
    assert G == N / 160000 - c2 and 0 < r32 < G < r12
    db = d['budget_identity']
    for key, value in [('parent_total_norm_squared', N), ('fixed_ACT_delta_squared', c2),
                       ('W1_radius_squared', r12), ('W3_radius_squared', r32), ('remaining_joint_squared', G)]:
        assert f(db[key]) == value
    R1, R3, RG = (f(db[key]) for key in ('R1_upper', 'R3_upper', 'sqrt_G_upper'))
    for root, rad in [(R1, r12), (R3, r32), (RG, G)]:
        ceil_check(root, rad, counts)
    a = {name: f(b['support_W3_norm_upper'][name]) for name in PROFILES}
    monotonic = G - 2 * R3 ** 2 - a[PROFILES[-1]] * R3
    assert f(db['derivative_numerator_uniform_positive_lower']) == monotonic > 0
    L = f(old['constants']['GELU_L'])
    assert L == Fraction(113, 100)
    expected = {name: {key: [] for key in r['outcomes'][name]} for name in PROFILES}
    summaries = []
    conditional_finite = 0
    assert len(d['rows']) == len(old['rows']) == 31
    for row, source in zip(d['rows'], old['rows']):
        i, y, j = row['row'], row['target'], row['competitor']
        assert (i, y, j) == (source['row'], source['target'], source['preselected_competitor'])
        assert row['saved_support_row_count_lower'] == source['minimum_row_count_not_excluded_by_support_mass']
        M, D, K = (f(row[key]) for key in ('M_upper', 'D_upper', 'K_upper'))
        assert M == f(source['full_ideal_parent_margin']['upper'])
        assert D == f(source['full_ideal_parent_hidden_difference_norm_upper'])
        assert K == L * f(source['X_pair_C_upper_reused']) and K > 0
        summary = {'row': i, 'target': y, 'competitor': j,
                   'support_row_count_necessary_lower': row['saved_support_row_count_lower'], 'profiles': {}}
        for name in PROFILES:
            e = row['profiles'][name]
            A = a[name]
            oldU = f(source['same_full_ideal_graph_profile_results'][name]['joint_margin_upper'])
            assert f(e['saved_same_caps_bin_upper']) == oldU
            U = f(e['same_caps_closed_form_upper'])
            remaining = (U - M - R3 * D) / (K * (A + R3))
            ceil_check(remaining, G - r32, counts)
            assert U <= oldU
            rectangle = f(e['global_removed_fixed_layer_caps_upper'])
            assert rectangle == M + R3 * D + K * (A + R3) * R1
            cauchy = f(e['layer_caps_removed_fixed_global_Cauchy_upper'])
            B = (cauchy - M - K * G / 2) / RG
            ceil_check(B, D ** 2 + (K * A) ** 2, counts)
            q1 = f(e['necessary_W1_norm_given_fixed_W3_cap_lower'])
            q3 = f(e['necessary_W3_norm_given_fixed_global_lower'])
            assert q1 == max(Fraction(0), -M - R3 * D) / (K * (A + R3))
            assert q3 == max(Fraction(0), -M - K * A * RG) / (D + K * RG)
            q1rel = f(e['necessary_W1_relative_given_fixed_W3_cap_lower'])
            if q1 > 0:
                ceil_check(q1 / q1rel, f(b['parent_squared']['scorer.1']), counts)
            else:
                assert q1rel == 0
            q3rel = f(e['necessary_W3_relative_given_fixed_global_lower'])
            assert q3rel == q3 / a[PROFILES[-1]]
            above1, above3 = q1 ** 2 > r12, q3 ** 2 > r32
            assert e['fixed_W3_necessary_W1_norm_exceeds_original_layer_cap'] == above1
            assert e['fixed_global_necessary_W3_norm_exceeds_original_layer_cap'] == above3
            m = max(Fraction(0), -M)
            jl = f(e['layer_caps_free_necessary_joint_norm_lower'])
            if m > 0:
                assert jl > 0
                denominator_root = 2 * m / jl - B
                ceil_check(denominator_root, B ** 2 + 2 * K * m, counts)
                assert M + B * jl + K * jl ** 2 / 2 <= 0
            else:
                assert jl == 0
            gl = f(e['layer_caps_free_necessary_global_relative_lower'])
            floor_check(gl, (jl ** 2 + c2) / N, counts)
            og = e['only_global_relaxation_with_fixed_layer_caps']
            assert og['applicable_to_already_strictly_excluded_row_profile'] == (oldU < 0)
            finite_global = None
            if oldU < 0 and above1:
                assert og['status'] == 'NO_GLOBAL_RADIUS_CAN_REMOVE_NECESSARY_EXCLUSION_WITH_BOTH_LAYER_RADII_FIXED'
                assert og['required_global_relative_lower'] is None
            elif oldU < 0:
                assert og['status'] == 'NECESSARY_GLOBAL_BUDGET_INCREASE_LOWER_BOUND_ONLY'
                needed = f(og['required_remaining_joint_squared_lower'])
                assert needed == r32 + q1 ** 2 and needed > G
                required = f(og['required_global_relative_lower'])
                floor_check(required, (needed + c2) / N, counts)
                assert f(og['relative_to_original_global_limit_lower']) == 400 * required
                finite_global = float(400 * required)
                conditional_finite += 1
            else:
                assert og['status'] == 'NO_GLOBAL_INCREASE_NECESSITY_INFERRED_FROM_PRIOR_NONEXCLUSION'
                assert og['required_global_relative_lower'] is None
            for key, val in [('same_caps_closed_form_excluded_rows', U),
                             ('global_removed_fixed_layers_excluded_rows', rectangle),
                             ('layers_removed_fixed_global_Cauchy_excluded_rows', cauchy)]:
                if val < 0 or (val == 0 and j < y):
                    expected[name][key].append(i)
            if above1:
                expected[name]['fixed_W3_requires_W1_layer_increase_rows'].append(i)
            if above3:
                expected[name]['fixed_global_requires_W3_layer_increase_rows'].append(i)
            summary['profiles'][name] = {
                'same_caps_upper': float(U), 'no_global_upper': float(rectangle),
                'no_layers_global_upper': float(cauchy),
                'necessary_W1_relative_lower': float(q1rel),
                'necessary_W1_multiple_of_original_layer_cap_lower': float(200 * q1rel),
                'necessary_W3_relative_lower': float(q3rel),
                'necessary_W3_multiple_of_original_layer_cap_lower': float(200 * q3rel),
                'no_layers_necessary_global_relative_lower': float(gl),
                'no_layers_necessary_multiple_of_original_global_lower': float(400 * gl),
                'only_global_fixed_layers_status': og['status'],
                'only_global_fixed_layers_necessary_multiple_lower': finite_global}
            counts['profile_pair_checks'] += 1
        summaries.append(summary)
        counts['source_rows_checked'] += 1
    assert expected == r['outcomes']
    assert counts['source_rows_checked'] == 31 and counts['profile_pair_checks'] == 93
    assert r['counts']['directed_sqrt_enclosures'] == 5 + 3 * 93 + conditional_finite == 304
    assert r['counts']['verified_input_files'] == 3 and r['counts']['verified_input_bytes'] == 1903896
    for key in ('new_X_W_or_anchor_decodes', 'new_model_runtime_calls', 'new_optimizer_or_fit',
                'new_preactivation_or_GELU_evaluations', 'original_any4_event_reruns', 'production_budget_changes'):
        assert r['counts'][key] == 0
    assert not r['actual_model_budget_causality_or_feasibility_established']
    args.out.mkdir(mode=0o700, exist_ok=False)
    verification = {'status': 'ALL_SAVED_BYTES_AND_RATIONAL_RELATIONS_VERIFIED', 'counts': counts,
                    'output_manifest_sha256': digest(manifest_bytes),
                    'source_sha256': digest(Path(__file__).read_bytes()),
                    'cpu_seconds_before_verification_serialization': time.process_time() - cpu,
                    'wall_seconds_before_verification_serialization': time.monotonic() - start,
                    'scope': 'Independent saved-rational identities and square-enclosure checks; no new square roots, inputs/neurons/models, scientific-module execution or optimization.'}
    (args.out / 'INTEGRITY_VERIFICATION.json').write_text(json.dumps(verification, indent=2, sort_keys=True) + '\n')
    saved_summary = {'schema': 'hepta-saved-budget-display-summary-v1', 'rows': summaries,
                     'display_numbers_are_not_decision_inputs': True,
                     'row_classification': expected, 'original_terminal': original_stdout['terminal'],
                     'no_new_scientific_event': True}
    (args.out / 'SAVED_RESULTS_SUMMARY.json').write_text(json.dumps(saved_summary, indent=2, sort_keys=True) + '\n')
    with (args.out / 'TRAIN31_NECESSARY_BUDGETS.csv').open('w', newline='') as stream:
        keys = ['row', 'target', 'competitor', 'profile', 'support_row_count_necessary_lower'] + list(summaries[0]['profiles'][PROFILES[0]])
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        for row in summaries:
            for name in PROFILES:
                writer.writerow(dict(row=row['row'], target=row['target'], competitor=row['competitor'],
                                     profile=name, support_row_count_necessary_lower=row['support_row_count_necessary_lower'],
                                     **row['profiles'][name]))
    print(json.dumps(verification, sort_keys=True))

if __name__ == '__main__':
    main()
