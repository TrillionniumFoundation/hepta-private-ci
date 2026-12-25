"""Verify saved capacity outputs and first crossings; never recompute capacities."""
from fractions import Fraction
from pathlib import Path
import hashlib, json, time

def q(x):
    return Fraction(int(x['numerator']), int(x['denominator']))

def main():
    started = time.process_time()
    root = Path(__file__).resolve().parent.parent
    out = root / 'b49_state_capacity_execution_v1'
    envelope = json.loads((out / 'SUPERVISOR_RESULT.json').read_bytes())
    assert envelope['diagnostic_completed'] and envelope['child_exit_code'] == 0
    assert envelope['input_sources_unchanged'] and not envelope['timed_out']
    for spec in envelope['outputs']:
        raw = (out / spec['path']).read_bytes()
        assert len(raw) == spec['bytes']
        assert hashlib.sha256(raw).hexdigest() == spec['sha256']
    raw = (out / 'scientific/RESULT.json').read_bytes()
    result = json.loads(raw)
    assert hashlib.sha256(raw).hexdigest() == 'f780f1ca9ea83b5b5bd9a5d3f1d8f8f1a988c258e96385ac8df47b3edc44028f'
    a = result['answer']
    assert a['cardinality_bound_admitted'] and not a['binding_or_nonempty_domain_inconsistency']
    positive = a['positive_support_positions']
    zero = a['zero_support_positions']
    assert len(positive) == 45 and len(zero) == 2226
    assert not set(positive).intersection(zero) and len(set(positive + zero)) == 2271
    states = [json.loads(x) for x in (out / 'scientific/ALL_STATE_CAPACITIES.jsonl').read_bytes().splitlines()]
    assert len(states) == 2271 and [s['state_position'] for s in states] == sorted(positive + zero)
    assert [s['state_position'] for s in states if s['positive_multiplier_support']] == positive
    indexed = {s['state_position']: s for s in states}
    checks = []
    for name, domain in a['domains'].items():
        k = q(domain['capacity_K'])
        ordered = [json.loads(x) for x in (out / 'scientific' / domain['ranked_prefix_file']['path']).read_bytes().splitlines()]
        assert len(ordered) == 45 and set(s['state_position'] for s in ordered) == set(positive)
        cap = lambda s: q(indexed[s][name]['capacity']['a']) + q(indexed[s][name]['capacity']['b']) * k
        assert [s['state_position'] for s in ordered] == sorted(positive, key=lambda s: (-cap(s), s))
        assert all(cap(s) == 0 for s in zero)
        first = ordered[0]
        first_value = q(first['prefix']['a']) + q(first['prefix']['b']) * k
        assert first['rank'] == 1 and first['state_position'] == 2263
        assert first_value == cap(2263)
        for label, view in domain['threshold_views'].items():
            delta = q(view['Delta'])
            assert view['k_min'] == 1 and q(view['previous_value']) == 0
            assert 0 < delta < q(view['crossing_value']) == first_value
            assert view['strict_previous_below'] and view['crossing_ge'] and not view['crossing_equal']
            checks.append({'domain': name, 'parameter_view': label, 'k_min': 1, 'strict_first_crossing': True})
    receipt = {'schema': 'wsp-root-saved-state-capacity-review-v1', 'passed': True,
               'result_sha256': hashlib.sha256(raw).hexdigest(), 'complete_outputs_hashed': len(envelope['outputs']),
               'all_state_identities_checked': 2271, 'positive_supports_per_domain': 45,
               'saved_capacity_sortings_checked': 2, 'thresholds_checked': checks,
               'new_capacity_endpoint_evaluations': 0, 'original_dual_or_H_or_model_or_solver_calls': 0,
               'does_not_prove_two_errors_or_a_unique_error_state': True,
               'root_NDU_loss_or_OOS_quality_claim': False, 'CPU_seconds': time.process_time() - started}
    target = Path(__file__).parent / 'ROOT_SAVED_CAPACITY_REVIEW.json'
    with target.open('xb') as f:
        f.write((json.dumps(receipt, indent=2, sort_keys=True) + '\n').encode())
    print(json.dumps(receipt, sort_keys=True))

if __name__ == '__main__':
    main()
