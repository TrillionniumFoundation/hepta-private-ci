"""Read-only collection verification; no PMF evaluation or scientific rerun."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import math
import struct


ROOT = Path(__file__).resolve().parent
COUNTS = {'exact_fraction_records': 0, 'public_fraction_records': 0}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def exact(value):
    if isinstance(value, dict):
        if set(value) == {'signed_numerator_hex', 'denominator_hex'}:
            numerator = int(value['signed_numerator_hex'], 16)
            denominator = int(value['denominator_hex'], 16)
            assert denominator > 0 and math.gcd(numerator, denominator) == 1
            assert format(numerator, 'x') == value['signed_numerator_hex']
            assert format(denominator, 'x') == value['denominator_hex']
            assert max(abs(numerator).bit_length(), denominator.bit_length()) <= 65536
            COUNTS['exact_fraction_records'] += 1
            return Fraction(numerator, denominator)
        return {key: exact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [exact(item) for item in value]
    return value


def public(value):
    if type(value) is Fraction:
        numerator = abs(value.numerator)
        denominator = value.denominator
        a = numerator.to_bytes(max(1, (numerator.bit_length() + 7) // 8), 'big')
        b = denominator.to_bytes((denominator.bit_length() + 7) // 8, 'big')
        raw = struct.pack('>BII', int(value < 0), len(a), len(b)) + a + b
        q = value * (1 << 48)
        COUNTS['public_fraction_records'] += 1
        return {'display': float(value),
                'Q48': [q.numerator // q.denominator, -((-q.numerator) // q.denominator)],
                'sha256': hashlib.sha256(raw).hexdigest(),
                'numerator_bits': numerator.bit_length(), 'denominator_bits': denominator.bit_length()}
    if isinstance(value, dict):
        return {key: public(item) for key, item in value.items()}
    if isinstance(value, list):
        return [public(item) for item in value]
    return value


def run():
    freeze = json.loads((ROOT / 'SOURCE_FREEZE.json').read_bytes())
    for name, expected in freeze['files'].items():
        assert pin((ROOT / name).read_bytes()) == expected, name
    execution = json.loads((ROOT / 'EXECUTION_RECEIPT.json').read_bytes())
    assert execution['scientific_completed'] is True and execution['returncode'] == 0
    assert execution['subprocess_attempts'] == 1 and execution['automatic_retries'] == 0
    for name, expected in execution['artifacts'].items():
        assert expected is not None and pin((ROOT / name).read_bytes()) == expected, name
    result_raw = (ROOT / 'run/RESULT.json').read_bytes()
    assert result_raw == (ROOT / 'run/SUMMARY.json').read_bytes()
    result = json.loads(result_raw)
    certificate_raw = (ROOT / 'run/CERTIFICATE.private.json').read_bytes()
    assert pin(certificate_raw) == result['exact_certificate']
    certificate = exact(json.loads(certificate_raw))
    for key in ['absolute', 'comparisons', 'common_threshold', 'q']:
        assert public(certificate[key]) == result['findings'][key], key
    assert certificate['partition'] == [Fraction(0), Fraction(1)]
    assert certificate['q'] == Fraction(23357967425323, 1 << 48)
    assert result['saved_PMFS_decoded'] == 6
    assert result['original_endpoint_metric_hash_checks'] == 24
    assert result['tail_crosschecks_completed'] == result['expected_tail_crosschecks'] == 12
    assert result['reference_query_points'] == 3
    assert result['completed_relative_comparisons'] == 4
    assert result['completed_common_threshold_checks'] == 6
    assert result['new_Actor_DP_gradient_world_policy_parameter_entropy_native_solver_calls'] == [0] * 9
    comparisons = certificate['comparisons']
    assert comparisons['candidate_minus_e6']['all_theta_four_budgets'] is True
    assert comparisons['safe_minus_e6']['all_theta_four_budgets'] is True
    assert comparisons['candidate_minus_safe']['four_budget_intervals'] == []
    assert comparisons['global_minus_e6']['four_budget_intervals'] == []
    ranges = comparisons['candidate_minus_safe']['ranges']
    assert ranges['CVaR']['minimum']['value'] > 0 and ranges['calls']['minimum']['value'] > 0
    root, = comparisons['candidate_minus_safe']['J_isolated_roots']
    assert 0 < root < 1
    assert comparisons['candidate_minus_safe']['strict_J_positive_intervals'] == [
        {'lo': root, 'hi': Fraction(1), 'open_lo': True, 'open_hi': False}]
    common = certificate['common_threshold']
    assert common['candidate_rectangle_proved'] is True
    assert common['parent_interval_proved'] is False
    assert all(not row['CVaR_minimizing_threshold'] for row in common['parent_eta21_over20'])
    # Explain the failed predeclared threshold from an already exported line.
    # This is not a replacement threshold test or a new policy selection.
    parent_upper_loss = max(row['eta'] for row in certificate['models']['e6']['risk_lines'])
    discrepancy = parent_upper_loss - Fraction(21, 20)
    assert discrepancy == Fraction(1, 360287970189639680)
    audit = {'schema': 'hepta-readonly-law-mixture-collection-v1', 'passed': True,
             'verified_frozen_files': len(freeze['files']), 'counts': dict(COUNTS),
             'result': pin(result_raw), 'exact_certificate': pin(certificate_raw),
             'source_freeze': pin((ROOT / 'SOURCE_FREEZE.json').read_bytes()),
             'execution_receipt': pin((ROOT / 'EXECUTION_RECEIPT.json').read_bytes()),
             'parent_eta_hypothesis_remains_false': True,
             'saved_parent_loss_minus_21_over20': [discrepancy.numerator, discrepancy.denominator],
             'fixed_q_all_theta_budget_quantifier': 'only q=23357967425323/2^48, theta in [0,1]',
             'rectangle_quantifier': 'only candidate eta=1 minimizing-threshold identity for q in [0,fixed_q], theta in [0,1]',
             'new_PMF_evaluations_Actor_DP_gradient_world_native_solver_entropy': [0] * 8,
             'scope': 'Verify saved bytes, exact exported scalar identities and result completeness; no scientific rerun.'}
    raw = (json.dumps(audit, sort_keys=True, indent=2) + '\n').encode()
    with (ROOT / 'COLLECTION_AUDIT.json').open('xb') as stream:
        stream.write(raw)
    print(json.dumps({'audit': pin(raw), 'counts': COUNTS}, sort_keys=True))


if __name__ == '__main__':
    run()
