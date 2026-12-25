"""Post-run byte and scalar-record collection; no L1, Gram or model recomputation."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import os
import time

ROOT = Path(__file__).resolve().parent


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def put(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (ROOT / name).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def value(record):
    numerator = int(record['signed_numerator_hex'], 16)
    denominator = int(record['denominator_hex'], 16)
    out = Fraction(numerator, denominator)
    assert denominator > 0 and (out.numerator, out.denominator) == (numerator, denominator)
    assert record['display_is_not_an_outward_bound'] is True
    assert record['display'] == float(out)
    return out


def main():
    start, wall = time.process_time(), time.monotonic()
    freeze = json.loads((ROOT / 'SOURCE_FREEZE.json').read_bytes())
    for name, identity in freeze['files'].items():
        assert pin((ROOT / name).read_bytes()) == identity
    execution = json.loads((ROOT / 'EXECUTION_RECEIPT.json').read_bytes())
    assert execution['returncode'] == 0 and execution['scientific_completed'] is True
    for name, identity in execution['artifacts'].items():
        assert pin((ROOT / name).read_bytes()) == identity
    raw = (ROOT / 'run/RESULT.json').read_bytes()
    assert raw == (ROOT / 'run/SUMMARY.json').read_bytes()
    result = json.loads(raw)
    protocol = json.loads((ROOT / 'PROTOCOL.json').read_bytes())
    assert result['protocol'] == pin((ROOT / 'PROTOCOL.json').read_bytes())
    assert result['completed'] is True and result['active_bounds'] == {}
    assert result['completed_arms'] == 14 and set(result['arms']) == set(protocol['arm_order'])
    assert protocol['input_semantics']['action_order'] == ['STOP', 'WAIT', 'READ', 'REPAIR', 'SUBMIT_0', 'SUBMIT_1']
    assert result['new_Gram_feature_Actor_DP_gradient_world_parameter_entropy_calls'] == [0] * 8
    assert result['new_factorization_head_energy_native_optimizer_solver_calls'] == [0] * 5
    expected_pairs = {str(a) + ':' + str(b) for a in range(6) for b in range(a + 1, 6)}
    rows = []
    total_pairs = improved = 0
    for name in protocol['arm_order']:
        arm = result['arms'][name]
        assert json.loads((ROOT / 'run/arms' / (name + '.json')).read_bytes()) == arm
        old, common = value(arm['prior_common_score_upper_Q80']), value(arm['refined_common_score_upper'])
        scores = list(map(value, arm['per_action_score_upper']))
        assert len(scores) == 6 and scores[0] == 0 and scores[4] == scores[5]
        assert common == max(scores) and 0 <= common <= old
        assert set(arm['action_pairs']) == expected_pairs
        better = 0
        for key, pair in arm['action_pairs'].items():
            a, b = pair['a'], pair['b']
            assert key == str(a) + ':' + str(b)
            bound = value(pair['bound'])
            assert 0 <= bound <= scores[a] + scores[b] <= 2 * common
            better += bound < 2 * old
            total_pairs += 1
        assert better == arm['pair_bounds_strictly_smaller_than_prior_two_common']
        assert arm['common_upper_strictly_smaller'] == (common < old)
        improved += common < old
        rows.append({'arm': name, 'old_common_display': float(old), 'new_common_display': float(common),
                     'per_action_display': list(map(float, scores)), 'pairs_below_previous_two_common': better,
                     'display_values_are_not_outward_bounds': True})
    assert total_pairs == 210
    q = json.loads((ROOT / 'run/QUALIFICATION.json').read_bytes())
    assert q['passed'] is True and q['action_pair_inequalities'] == 720
    counters = result['saved_words_counters']
    for key, expected in [('L1_absolute_summation_terms', 8736), ('L1_forms_completed', 182),
                          ('Q80_root_bounds_completed', 56), ('action_pair_certificates_completed', 210)]:
        assert counters[key] == expected
    event_pins = {p.name: pin(p.read_bytes()) for p in sorted((ROOT / 'run/events').glob('*.json'))}
    put('EVENT_MANIFEST.json', event_pins)
    aggregate = {'schema': 'hepta-Schur-box-pair-aggregate-v2', 'completed': True,
                 'complete_saved_heads': 14, 'complete_pairs': total_pairs,
                 'strictly_smaller_common_upper_heads': improved,
                 'all_original_objects_and_pairs_retained': True, 'action_order': protocol['input_semantics']['action_order'],
                 'rows': rows, 'actual_counters': counters,
                 'child_CPU_seconds': execution['child_CPU_seconds'], 'outer_wall_seconds': execution['wall_seconds'],
                 'synthetic_qualification': q, 'new_Actor_DP_gradient_world_calls': [0] * 4,
                 'real_state_preservation_or_NDU_gain_claim': False}
    put('AGGREGATE.json', aggregate)
    receipt = {'schema': 'hepta-Schur-box-pair-postrun-collection-v2', 'passed': True,
               'checked_frozen_files': len(freeze['files']), 'checked_execution_artifacts': len(execution['artifacts']),
               'checked_events': len(event_pins), 'checked_saved_heads': 14, 'checked_scalar_pair_records': total_pairs,
               'source': pin(Path(__file__).read_bytes()), 'original_RESULT': pin(raw),
               'new_L1_energy_Gram_factor_model_DP_gradient_world_runs': [0] * 8,
               'collection_CPU_seconds': time.process_time() - start,
               'collection_wall_seconds': time.monotonic() - wall}
    put('COLLECTION_AUDIT.json', receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    main()
