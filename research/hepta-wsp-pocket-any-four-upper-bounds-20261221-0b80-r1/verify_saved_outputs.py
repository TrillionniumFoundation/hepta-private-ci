"""Check saved binary/threshold identities; no new neuron or model evaluation."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import time

started, cpu = time.monotonic(), time.process_time()
root = Path('/tmp/wsp0b80-any-four-completed-recovery-v1/recovered')
work = Path('/workspace/scratch/0b80cd98f64f/pocket_any_four_reachability')
dest = Path('/tmp/wsp0b80-any-four-completed-recovery-v1/verification')
dest.mkdir(mode=0o700, exist_ok=False)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def f(value):
    return Fraction(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16))

def read(path):
    return json.loads(path.read_bytes())

manifest_raw = (root / 'output/OUTPUT_MANIFEST.json').read_bytes()
assert digest(manifest_raw) == '09b0f9386cd87dd3dd9aebcbd926c91541db4c36c165a13f58b329462cdd25b8'
manifest = json.loads(manifest_raw)
for record in manifest:
    raw = (root / 'output' / record['path']).read_bytes()
    assert len(raw) == record['bytes'] and digest(raw) == record['sha256']
assert digest((root / 'any_four_upper_bound.py').read_bytes()) == 'fab31cef01a650964444958bacb7913cc21cab9c2ac4afd8e6a8de311006d81e'
assert digest((root / 'PROTOCOL_FROZEN.json').read_bytes()) == 'f5bc94844339ebba09cd1209f1693d56da2020fc5fe231a5e3745406bcf8f061'
r = read(root / 'output/RESULT.json')
d = read(root / 'output/DETAILED_BOUNDS.private.json')
old = read(work / 'prior/DETAILED_BOUNDS.original.json')
selection = read(work / 'PRIOR_WITNESS_SELECTION.json')
stdout = read(work / 'ORIGINAL_STDOUT.log')
assert stdout['result'] == r
assert stdout['terminal_observation']['output_manifest_sha256'] == digest(manifest_raw)
assert stdout['terminal_observation']['aggregate_artifact_bytes'] == sum(x['bytes'] for x in manifest) + len(manifest_raw)
assert r['status'] == 'ANY_FOUR_FULL_IDEAL_UPPER_BOUNDS_COMPLETE'
assert r['counts']['stored_parent_anchor_records'] == 47616
assert r['counts']['reused_prior_parent_anchor_intervals'] == 248
assert r['counts']['analytic_preactivation_dots'] == 47368
assert r['counts']['analytic_preactivation_scalar_products'] == 36378624
assert len(d['rows']) == len(selection['witnesses']) == 31
binary = (root / 'output/PARENT_ANCHORS.private.bin').read_bytes()
assert len(binary) == 8189952 and digest(binary) == 'f44c923662667c8abe9ffbab2b86cb20aa7dfc7ff8d71251c6fe1b2ff7ef35de'
assert d['anchor_binary']['bytes'] == len(binary) and d['anchor_binary']['sha256'] == digest(binary)
profiles = ['fixed_rows_0_3', 'any_at_most_four_rows', 'all_768_rows_relaxation']
prefix = [f(x) for x in d['budgets']['prefix_squared_norm']]
assert len(prefix) == 769 and prefix[0] == 0 and all(a <= b for a, b in zip(prefix, prefix[1:]))
assert prefix[-1] == f(d['budgets']['parent_squared']['scorer.3'])
assert sorted(d['budgets']['parent_W3_descending_squared_word_order']) == list(range(768))
bins = {x['index']: x for x in d['budgets']['same_64_bins_as_prior_event']}
assert len(bins) == 64
offset, checked, reused, support_checks = 0, 0, 0, 0
excluded = {name: [] for name in profiles}
histogram, row_table = {}, []
for row, selected in zip(d['rows'], selection['witnesses']):
    i, y, j = row['row'], row['target'], row['preselected_competitor']
    assert (i, y, j) == (selected['row'], selected['target'], selected['witness_competitor'])
    assert row['row_id'] == selected['row_id'] and row['input_id'] == selected['input_id']
    assert [v['option'] for v in row['options']] == [y, j]
    for option in row['options']:
        assert option['anchor_binary_offset'] == offset
        assert option['anchor_records'] == 768 and option['anchor_binary_bytes'] == 768 * 172
        for coordinate in range(768):
            raw = binary[offset:offset + 172]
            assert len(raw) == 172
            z_int = int.from_bytes(raw[:72], 'little', signed=True)
            lo_int = int.from_bytes(raw[72:122], 'little', signed=True)
            hi_int = int.from_bytes(raw[122:], 'little', signed=True)
            assert lo_int <= hi_int
            if coordinate < 4:
                original = old['rows'][i]['anchors'][option['option']]['parent'][coordinate]
                assert original['coordinate'] == coordinate
                z = f(original['preactivation']) * (1 << 298)
                low, high = f(original['GELU']['lower']), f(original['GELU']['upper'])
                lo_expected = (low.numerator << 128) // low.denominator
                hi_expected = -((-(high.numerator << 128)) // high.denominator)
                assert z.denominator == 1 and z_int == z.numerator
                assert lo_int == lo_expected and hi_int == hi_expected
                reused += 1
            checked += 1
            offset += 172
    upper = []
    for name in profiles:
        value = row['same_full_ideal_graph_profile_results'][name]
        u = f(value['joint_margin_upper'])
        assert value['strictly_excluded'] == (u < 0)
        assert value['tie_only_excluded'] == (u == 0 and j < y)
        assert value['top1_necessary_condition_failed'] == (u < 0 or (u == 0 and j < y))
        if value['top1_necessary_condition_failed']:
            excluded[name].append(i)
        upper.append(u)
    assert upper[0] <= upper[1] <= upper[2]
    thresholds = []
    assert len(row['support_threshold_bins']) == len(bins)
    for item in row['support_threshold_bins']:
        hi = f(bins[item['bin']]['high'])
        B, base = f(item['B_upper']), f(item['base_upper'])
        assert B >= 0
        if B == 0 and base < 0:
            assert item['support_norm_lower'] is None
            assert item['meaning'] == 'EMPTY_BY_NEGATIVE_UPPER'
        else:
            expected = Fraction(0) if B == 0 else max(Fraction(0), -base / B - hi)
            assert f(item['support_norm_lower']) == expected
            thresholds.append(expected)
        support_checks += 1
    T = min(thresholds) if thresholds else None
    assert row['all_bins_excluded_independently_of_support'] == (T is None)
    assert (row['necessary_support_norm_lower'] is None) == (T is None)
    if T is not None:
        assert f(row['necessary_support_norm_lower']) == T
    k = next((k for k, mass in enumerate(prefix) if mass >= T ** 2), None) if T is not None else None
    assert row['minimum_row_count_not_excluded_by_support_mass'] == k
    assert row['any_four_excluded_by_exact_support_mass'] == (T is None or prefix[4] < T ** 2)
    assert row['all_rows_excluded_by_exact_support_mass'] == (T is None or prefix[-1] < T ** 2)
    key = '>768' if k is None else str(k)
    histogram[key] = histogram.get(key, 0) + 1
    row_table.append({'row': i, 'target': y, 'competitor': j,
                      'fixed4_upper': str(upper[0]), 'fixed4_upper_float': float(upper[0]),
                      'any4_upper': str(upper[1]), 'any4_upper_float': float(upper[1]),
                      'all768_upper': str(upper[2]), 'all768_upper_float': float(upper[2]),
                      'necessary_support_norm_lower': str(T) if T is not None else None,
                      'necessary_support_norm_lower_float': float(T) if T is not None else None,
                      'minimum_row_count_not_excluded_by_support_mass': k,
                      'any4_excluded_by_exact_support_mass': row['any_four_excluded_by_exact_support_mass'],
                      'all768_excluded_by_exact_support_mass': row['all_rows_excluded_by_exact_support_mass']})
assert checked == 47616 and reused == 248 and offset == len(binary) and support_checks == 1984
assert excluded == r['excluded_wrong_rows']
for name in profiles:
    assert r['top1_count_upper_on_original_train32'][name] == 32 - len(excluded[name])
report = {'schema': 'hepta-any-four-saved-output-integrity-v1', 'status': 'SAVED_OUTPUT_INTEGRITY_AND_ARITHMETIC_VERIFIED',
          'source_result_sha256': digest((root / 'output/RESULT.json').read_bytes()),
          'source_detailed_sha256': digest((root / 'output/DETAILED_BOUNDS.private.json').read_bytes()),
          'anchor_sha256': digest(binary), 'anchor_records_checked': checked,
          'anchor_lower_upper_order_checks': checked, 'reused_prior_anchor_exact_checks': reused,
          'profile_decision_checks': 93, 'support_threshold_saved_arithmetic_checks': support_checks,
          'excluded_counts': {key: len(value) for key, value in excluded.items()},
          'minimum_support_row_count_histogram': histogram,
          'new_neuron_evaluations': 0, 'new_X_or_W_matrix_decodes': 0,
          'new_model_runtime_calls': 0, 'new_bound_event_runs': 0,
          'scope': 'Binary/hash/schema, old248 interval identity and arithmetic consistency of saved threshold/decision fields. Does not independently re-evaluate new preactivations or GELU.',
          'verification_cpu_seconds_before_serialization': time.process_time() - cpu,
          'verification_wall_seconds_before_serialization': time.monotonic() - started}
summary = {'schema': 'hepta-any-four-saved-results-summary-v1', 'rows': row_table,
           'excluded_counts': report['excluded_counts'], 'top1_count_upper_train32': r['top1_count_upper_on_original_train32'],
           'unresolved_wrong_rows': r['unresolved_wrong_rows'], 'minimum_support_row_count_histogram': histogram,
           'support_norms_upper': d['budgets']['support_W3_norm_upper'],
           'top4_parent_W3_indices_bound_only': d['budgets']['top_four_word_indices_are_bound_relaxation_not_a_candidate'],
           'terminal_observation': stdout['terminal_observation'], 'new_analytic_neuron_evaluations_in_summary': 0,
           'unresolved_or_positive_upper_is_not_a_feasible_candidate': True}
for name, data in [('INTEGRITY_VERIFICATION.json', report), ('SAVED_RESULTS_SUMMARY.json', summary)]:
    with (dest / name).open('x') as stream:
        json.dump(data, stream, sort_keys=True, indent=2)
        stream.write('\n')
keys = ('row', 'target', 'competitor', 'fixed4_upper_float', 'any4_upper_float', 'all768_upper_float',
        'minimum_row_count_not_excluded_by_support_mass', 'necessary_support_norm_lower_float')
print(json.dumps({'verification': report, 'compact_rows': [{k: v for k, v in row.items() if k in keys}
      for row in row_table]}, sort_keys=True))
