"""Recheck unchanged interval evidence and correct the exact fee-span bound."""
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    root = Path(sys.argv[1])
    raw_plan = (root / 'TRANSFER_CORRECTION_PLAN.json').read_bytes()
    assert sha(raw_plan) == sys.argv[2]
    plan = json.loads(raw_plan)
    for name, pin in plan['sources'].items():
        assert sha((root / name).read_bytes()) == pin
    raw_inputs = {}
    for name, pin in plan['inputs'].items():
        raw = Path(pin['path']).read_bytes()
        assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], name
        raw_inputs[name] = raw
    started = time.perf_counter()
    prior = json.loads(raw_inputs['primary_result'])
    matrix = json.loads(gzip.decompress(raw_inputs['interval_archive']))
    model = json.loads(raw_inputs['checkpoint'])
    native = json.loads(gzip.decompress(raw_inputs['native_response']))
    native_plan = json.loads(raw_inputs['native_plan'])
    assert prior['status'] == 'completed' and prior['all_tables_qualified']
    assert native['source_identity'] == native_plan['reader_source_identity']
    assert native['original_sha256'] == native_plan['inputs']['original']['sha256']
    assert native['original_sha256'] == native['candidate_sha256'] == sha(raw_inputs['checkpoint'])
    assert prior['interval_archive_sha256'] == sha(raw_inputs['interval_archive'])
    scale = 1 << matrix['fractional_bits']
    stored = {(str(t['drive']), str(F(t['dt']))): t['matrix'] for t in model['core']['tables']}
    reported = {(t['drive'], t['dt']): t for t in prior['tables']}
    assert len(stored) == len(reported) == len(matrix['tables']) == 12
    rows_checked = 0
    minimum_row_sum = F(2)
    reconstructed = []
    for table in matrix['tables']:
        key = (table['drive'], table['dt'])
        values = [[F(v) for v in row] for row in stored[key]]
        assert len(values) == 33 and all(len(row) == 33 for row in values)
        errors = []
        for i, row in enumerate(values):
            assert min(row) >= 0 and sum(row) > 0
            minimum_row_sum = min(minimum_row_sum, sum(row))
            erow = []
            for j, value in enumerate(row):
                lo = F(int(table['lower_hex'][i][j], 16), scale)
                hi = F(int(table['upper_hex'][i][j], 16), scale)
                assert 0 <= lo <= hi
                erow.append(max(abs(value - lo), abs(value - hi)))
            errors.append(erow)
            rows_checked += 1
        entry = max(max(row) for row in errors)
        row_l1 = max(sum(row) for row in errors)
        residual = max(abs(sum(row) - 1) for row in values)
        normalization = row_l1 + residual
        assert F(reported[key]['corrected_generator_entry_error_upper']) == entry
        assert F(reported[key]['corrected_generator_row_l1_error_upper']) == row_l1
        assert F(reported[key]['normalized_stored_kernel_row_l1_error_upper']) == normalization
        reconstructed.append(normalization)
    epsilon = max(reconstructed)
    assert epsilon == F(prior['largest_normalized_row_l1_error_upper'])
    fees = []
    edge_count = 0
    rows = 0
    for world in native['worlds']:
        rs = world['rows']
        rows += len(rs)
        for index, row in enumerate(rs):
            assert row['native_state_index'] == index
            tick = row['state']['tick']
            assert isinstance(tick, int) and 0 <= tick <= 6
            for branch in row['branches']:
                next_index = branch['next_native_state_index']
                assert 0 <= next_index < len(rs)
                assert tick < rs[next_index]['state']['tick'] <= 6
                word = bytes.fromhex(branch['fee_f64_le_hex'])
                assert len(word) == 8
                fee = F(struct.unpack('<d', word)[0])
                assert 0 <= fee <= F(1, 4)
                fees.append(fee)
                edge_count += 1
    assert rows == 792 and edge_count == 853
    old_assumption = max(fees) <= F(6, 25)
    assert not old_assumption
    old_value = 3 * epsilon * (2 + 6 * F(6, 25))
    assert F(prior['root_policy_value_transfer_error_upper']) == old_value
    new_value = F(21, 2) * epsilon
    new_gain = 21 * epsilon
    assert new_value > old_value
    result = {'schema': 'hepta.fit53-exact-fee-transfer-correction.v1',
              'status': 'completed', 'plan_sha256': sha(raw_plan),
              'matrix_certificate_reused_unchanged': True,
              'transition_entries_rechecked': rows_checked * 33,
              'strictly_positive_rows_checked': rows_checked,
              'minimum_exact_transition_row_sum': str(minimum_row_sum),
              'native_state_rows': rows, 'all_native_branches': edge_count,
              'maximum_exact_fee': str(max(fees)), 'maximum_fee_display': float(max(fees)),
              'old_fee_assumption_valid': old_assumption,
              'maximum_fee_excess_over_old_bound': str(max(fees) - F(6, 25)),
              'certified_fee_bound': '1/4', 'certified_payoff_span': '7/2',
              'transition_row_l1_error_upper': str(epsilon),
              'root_policy_value_transfer_error_upper': str(new_value),
              'root_policy_gain_transfer_error_upper': str(new_gain),
              'root_gain_transfer_error_display': float(new_gain),
              'fixed_policy_action_mapping_required': True,
              'counterfactual_all_state_retention_transferred': False,
              'independent_environment_truth_authenticated': False,
              'matrix_exponential_runs': 0, 'model_calls': 0, 'gradient_updates': 0,
              'wall_seconds': time.perf_counter() - started}
    for name, pin in plan['inputs'].items():
        assert Path(pin['path']).read_bytes() == raw_inputs[name], name
    result['inputs_unchanged'] = True
    out = root / 'transfer_correction_output'
    out.mkdir(exist_ok=False)
    raw = (json.dumps(result, indent=2, sort_keys=True) + '\n').encode()
    (out / 'RESULT.json').write_bytes(raw)
    print(json.dumps({'status': 'completed', 'result_sha256': sha(raw),
                      'new_gain_error': float(new_gain), 'old_assumption_valid': old_assumption,
                      'entries': rows_checked * 33, 'branches': edge_count,
                      'wall_seconds': result['wall_seconds']}))


if __name__ == '__main__':
    main()
