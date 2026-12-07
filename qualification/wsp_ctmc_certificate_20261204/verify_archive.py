"""Verify archived matrix and corrected-transfer result consistency."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    def read(name):
        return json.loads((root / name).read_text())
    manifest = read('MANIFEST.json')
    for item in manifest['files']:
        p = (root / item['path']).resolve()
        assert p.is_relative_to(root)
        raw = p.read_bytes()
        assert len(raw) == item['bytes'] and hashlib.sha256(raw).hexdigest() == item['sha256']
    primary = read('primary/uniformization_output/RESULT.json')
    correction = read('correction/RESULT.json')
    independent = read('independent/RESULT.json')
    assert primary['status'] == 'completed' and primary['all_tables_qualified']
    assert len(primary['tables']) == 12 and primary['fractional_bits'] == 512
    assert independent['matrix_certificate_passed'] and not independent['producer_code_imported']
    assert independent['entrywise_interval_containments'] == 13068
    assert independent['independent_fractional_bits'] == 384
    assert not independent['original_gain_bound_assumption_valid']
    assert not correction['old_fee_assumption_valid']
    assert correction['transition_entries_rechecked'] == 13068
    assert correction['strictly_positive_rows_checked'] == 396
    assert correction['all_native_branches'] == independent['native_fee_words'] == 853
    epsilon = F(primary['largest_normalized_row_l1_error_upper'])
    assert epsilon == F(independent['largest_normalized_row_l1_error_upper'])
    assert epsilon == F(correction['transition_row_l1_error_upper'])
    assert 21 * epsilon == F(correction['root_policy_gain_transfer_error_upper'])
    assert 21 * epsilon == F(independent['quarter_fee_gain_bound'])
    assert F(correction['maximum_exact_fee']) > F(6, 25)
    assert F(correction['maximum_exact_fee']) <= F(1, 4)
    assert all(t['all_reported_exact_error_fractions_match'] and t['all_row_sums_positive']
               for t in independent['tables'])
    assert primary['model_calls'] == independent['model_calls'] == correction['model_calls'] == 0
    assert correction['matrix_exponential_runs'] == 0
    print(json.dumps({'files_verified': len(manifest['files']),
                      'cross_result_exact_arithmetic_consistent': True,
                      'original_fee_premise_explicitly_false': True,
                      'corrected_gain_bound': float(21 * epsilon),
                      'private_matrix_recomputation_performed': False}))


if __name__ == '__main__':
    main()
