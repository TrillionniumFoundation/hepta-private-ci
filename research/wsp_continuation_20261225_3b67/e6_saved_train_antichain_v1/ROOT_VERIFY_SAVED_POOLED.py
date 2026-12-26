"""Independently check saved exact pooled metrics; no graph or model evaluation."""
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
from fractions import Fraction as F


def read_pinned(path, pin):
    raw = Path(path).read_bytes()
    assert len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256']
    return json.loads(raw)


def metrics(raw):
    q = {k: F(v) for k, v in raw.items()}
    assert q['tail_mass_strict'] <= F(1, 20) <= q['tail_mass_weak']
    assert q['risk'] == q['eta'] + 20 * q['hinge']
    assert q['J'] == q['mean'] - q['risk'] / 4 - q['calls'] / 100
    return q


def main():
    assert len(sys.argv) == 4
    resource.setrlimit(resource.RLIMIT_CPU, (5, 7))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    sys.set_int_max_str_digits(200000)
    cpu, wall = time.process_time(), time.monotonic()
    rp = {'bytes': 314991, 'sha256': '337093011fa432707dac5e7e67546bb1b88470deb06f81ff3abbb8637eaec7b9'}
    xp = {'bytes': 2413, 'sha256': 'c951905c8b7f55a106b416c0c0925b6c04d0d0eb789e6824851a011449fb4491'}
    report, result = read_pinned(sys.argv[1], rp), read_pinned(sys.argv[2], xp)
    assert result['passed'] is True and result['source_after_complete'] is True
    assert result['all_384_inputs_after_complete'] is True
    assert result['baseline_worlds_completed'] == result['diagnostic_worlds_completed'] == 128
    assert result['pooled_report'] == rp
    for key in ['TEST_member_reads', 'model_calls', 'fit_calls', 'parameter_writes',
                'independent_law_reads', 'new_Core_calls', 'new_native_calls']:
        assert result[key] == 0
    assert report['decision'] is None and report['production_eligible'] is False
    assert report['parameter_realizability_verified'] is False
    assert report['model_quality_on_new_data_evaluated'] is False
    base, checks = metrics(report['baseline']), []
    assert [p['tick'] for p in report['plans']] == list(range(7))
    for plan in report['plans']:
        values = metrics(plan['metrics'])
        changes = {k: F(v) for k, v in plan['actual_changes'].items()}
        vector = {k: F(v) for k, v in plan['vector_change'].items()}
        assert F(plan['fixed_eta']) == base['eta']
        assert all(changes[k] == values[k] - base[k] for k in ['J', 'mean', 'risk', 'calls'])
        assert changes['mean'] == vector['mean'] and changes['calls'] == vector['calls']
        assert vector['mean'] >= 0 and vector['hinge'] <= 0 and vector['calls'] <= 0
        lower = vector['mean'] - 5 * vector['hinge'] - vector['calls'] / 100
        assert lower == F(plan['J_lower']) and lower > 0
        assert changes['risk'] <= 20 * vector['hinge'] and changes['J'] >= lower
        assert plan['strict_J_certified_on_saved_TRAIN'] is True
        assert plan['abstract_policy_only'] is True and plan['decision'] is None
        checks.append({'tick': plan['tick'], 'exact_identities_passed': True,
                       'three_sufficient_gates_passed': True,
                       'J_lower_display': float(lower), 'J_change_display': float(changes['J'])})
    out = {'schema': 'hepta.e6-antichain.root-saved-pooled-audit.v1', 'passed': True,
           'source_report': rp, 'source_result': xp, 'plans': checks,
           'metric_quantile_and_risk_identities_checked': 8,
           'new_graph_DP_PMF_model_fit_TEST_native_calls': 0,
           'new_candidate_selection': False, 'parameter_realizability_verified': False,
           'decision': None, 'scope': 'Independent Fraction arithmetic on saved pooled records only.',
           'cpu_seconds': time.process_time() - cpu, 'wall_seconds': time.monotonic() - wall}
    with Path(sys.argv[3]).open('x') as handle:
        json.dump(out, handle, ensure_ascii=False, sort_keys=True, indent=2)
        handle.write('\n')
    print(json.dumps({'passed': True, 'plans': 7, 'scope': out['scope']}))


if __name__ == '__main__':
    main()
