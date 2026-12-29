"""Recompute public exact summary arithmetic; do not replay private PMFs."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json

B = Path(__file__).resolve().parent
S = B / 'new_sources'


def read(path):
    raw = (S / path).read_bytes()
    return json.loads(raw), {'path': path, 'bytes': len(raw),
                            'sha256': hashlib.sha256(raw).hexdigest()}


def study(prefix, pairs, labels, family):
    emp, ep = read(prefix + '/EMPIRICAL_POOLED_ENCLOSURES.json')
    stat, sp = read(prefix + '/PAIRED_STATISTICS.json')
    assert emp['pairs'] == stat['pairs'] == pairs
    assert stat['counts'] == dict.fromkeys(('iid', 'ood', 'pooled'), pairs)
    assert stat['interval_coordinates'] == stat['binding']['family_size'] == family
    rows = {(r['law'], r['cohort'], r['label']): r for r in emp['rows']}
    assert len(rows) == len(emp['rows']) == 6 * len(labels)
    assert set(rows) == {(law, cohort, label) for law in ('learned', 'independent')
                         for cohort in ('iid', 'ood', 'pooled') for label in labels}
    checks, differences = 0, []
    for r in rows.values():
        assert r['population_confidence_interval'] is False
        assert r['worlds'] == pairs * (2 if r['cohort'] == 'pooled' else 1)
        iv = {k: tuple(map(F, r[k])) for k in ('mean', 'risk', 'calls', 'J')}
        assert all(lo <= hi for lo, hi in iv.values())
        m, risk, c = (iv[k] for k in ('mean', 'risk', 'calls'))
        assert iv['J'] == (m[0] - risk[1] / 4 - c[1] / 100,
                           m[1] - risk[0] / 4 - c[0] / 100)
        checks += 5
    keys = set()
    for d in emp['differences']:
        key = tuple(d[k] for k in ('law', 'cohort', 'candidate', 'parent'))
        assert key not in keys
        keys.add(key)
        a = rows[key[:2] + (d['candidate'],)]
        b = rows[key[:2] + (d['parent'],)]
        delta, improvement = {}, {}
        for metric in ('mean', 'risk', 'calls', 'J'):
            al, ah = map(F, a[metric]); bl, bh = map(F, b[metric])
            exact = (al - bh, ah - bl)
            identical = (d['identity']['calls'] if metric == 'calls' else
                         d['identity']['payoff'] if metric != 'J' else
                         all(d['identity'].values()))
            if identical:
                exact = (F(), F())
            delta[metric] = tuple(map(str, exact))
            improvement[metric] = (-exact[1], -exact[0]) if metric in ('risk', 'calls') else exact
            assert improvement[metric] == tuple(map(F, d['improvement_intervals'][metric]))
            checks += 1
        gate = improvement['J'][0] > 0 and all(improvement[k][0] >= 0 for k in ('mean', 'risk', 'calls'))
        assert gate == d['empirical_joint_pass']
        differences.append({'comparison': key, 'exact_candidate_minus_parent': delta,
                            'display': {k: [float(F(x)) for x in v] for k, v in delta.items()},
                            'empirical_joint_pass': gate})
    statistical_keys, statistical_passes = set(), 0
    for row in stat['summaries']:
        key = tuple(row[k] for k in ('law', 'cohort', 'candidate', 'parent'))
        assert key not in statistical_keys
        statistical_keys.add(key)
        assert row['independent_observations'] == pairs
        q = {k: F(v) for k, v in row['lower_bounds'].items()}
        gate = q['J'] > 0 and all(q[k] >= 0 for k in ('mean', 'risk', 'calls'))
        assert gate == row['finite_sample_inequalities_pass']
        statistical_passes += int(gate)
    assert statistical_keys == keys and statistical_passes == 0
    assert not emp['production_eligible'] and not stat['production_adoption']
    assert not stat['current_population_qualification']
    return {'source_identities': [ep, sp], 'paired_units': pairs,
            'pooled_worlds': 2 * pairs, 'exact_arithmetic_checks': checks,
            'summary_rows': len(rows), 'comparison_rows': len(keys),
            'population_joint_passes': statistical_passes, 'differences': differences}


def main():
    studies = [study('holdout', 128, ('e6', 'direct', 'adam'), 9090),
               study('clock_scope/audit/observed', 512,
                     ('e6', 'direct', 'adam', 'gated_direct', 'gated_adam'), 15150)]
    budget = []
    for family, factor in ((9090, 14), (15150, 15), (21210, 15)):
        term = partial = F(1)
        for k in range(1, 25):
            term *= F(factor, k); partial += term
        upper = 2 * family / partial
        assert upper < F(1, 60)
        budget.append({'family': family, 'fixed_log_factor': factor,
                       'exact_failure_upper': str(upper)})
    result = {'schema': 'ndu.main-delta.public-summary-root-review.v1', 'passed': True,
              'main_commit': '0767cb0774c4ef2829f6b432d2f503ae95d9851e',
              'studies': studies, 'conditional_three_family_error_budget': budget,
              'scope': 'Public exact arithmetic and declared gates. Private per-world PMFs, external sampling provenance, native machine semantics and concentration assumptions are not reexecuted or established by this reader.',
              'new_model_target_training_native_or_sampling_calls': 0,
              'root_research_gain_or_production_adoption_claimed': False}
    out = B / 'ROOT_PUBLIC_SUMMARY_REVIEW.json'
    with out.open('x') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps({'passed': True, 'path': str(out),
                      'checks': [s['exact_arithmetic_checks'] for s in studies],
                      'population_joint_passes': [s['population_joint_passes'] for s in studies],
                      'bytes': out.stat().st_size,
                      'sha256': hashlib.sha256(out.read_bytes()).hexdigest()}))


if __name__ == '__main__':
    main()
