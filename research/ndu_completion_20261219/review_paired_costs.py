#!/usr/bin/env python3
"""Independent post-hoc arithmetic on fixed S32 and pure-control output laws.

Expected-reward decomposition is exact rational arithmetic. Decimal CE values
are numerical cross-checks, not outward-rounded bounds or population intervals.
No model or codec is imported; the original recorded law is not modified.
"""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def f(x):
    return F(int(x[0]), int(x[1]))


def report_value(x):
    return {'fraction': [str(x.numerator), str(x.denominator)], 'decimal': float(x)}


def aggregate(root, arm, phase):
    paths = sorted((root / arm / phase).glob('tree_*.json'))
    assert len(paths) == 8
    totals = {k: F() for k in ['expected_quality', 'expected_fee', 'expected_reward',
                              'expected_depth', 'uniform_path_joint_quality']}
    mass, terms, source_hashes = 0, [], {}
    continuous_policies, integer_policies = [], set()
    for path in paths:
        raw = path.read_bytes()
        source_hashes[str(path.relative_to(root))] = hashlib.sha256(raw).hexdigest()
        tree = json.loads(raw)
        for node in tree['policy_nodes']:
            policy = tuple(f(x) for x in node['normalized_represented_probabilities'])
            assert len(policy) == 5 and sum(policy) == 1
            continuous_policies.append(policy)
            integer_policies.add(tuple(node['integer_counts']))
        assert len(tree['leaves']) == 73
        assert sum(x['count'] for x in tree['leaves']) == 1024
        for leaf in tree['leaves']:
            weight = leaf['count']
            q, fee, reward = map(f, (leaf['quality'], leaf['fee'], leaf['reward']))
            assert weight >= 0 and q - fee == reward
            totals['expected_quality'] += weight * q
            totals['expected_fee'] += weight * fee
            totals['expected_reward'] += weight * reward
            totals['expected_depth'] += weight * leaf['depth']
            totals['uniform_path_joint_quality'] += q / (8 * 73)
            terms.append((weight, reward))
            mass += weight
    assert mass == 8192
    for key in totals:
        if key != 'uniform_path_joint_quality':
            totals[key] /= mass
    assert totals['expected_quality'] - totals['expected_fee'] == totals['expected_reward']
    with localcontext() as context:
        context.prec = 70
        moment = sum(Decimal(w) * (-Decimal(r.numerator) / Decimal(r.denominator)).exp()
                     for w, r in terms) / Decimal(mass)
        ce = str(-moment.ln())
    return totals, {'metrics': {k: report_value(v) for k, v in totals.items()},
                    'rho': 1, 'unquantized_ce_decimal_70_digit_context': ce,
                    'contexts': 8, 'leaf_mass': mass,
                    'source_tree_sha256': source_hashes,
                    'policy_diagnostics': {
                        'recorded_nodes': len(continuous_policies),
                        'unique_continuous_probability_vectors': len(set(continuous_policies)),
                        'integer_count_patterns': [list(x) for x in sorted(integer_policies)],
                        'continuous_range_by_action': [report_value(max(x[i] for x in continuous_policies)
                                                                    - min(x[i] for x in continuous_policies))
                                                       for i in range(5)],
                        'unchanged_integer_patterns_do_not_imply_identical_continuous_actor': True}}


def review(s32, pure):
    values, trials = {}, {}
    for trial, originals in [('s32', s32), ('pure_supervised', pure)]:
        root = originals / 'calculation'
        raw = (root / 'verification.json').read_bytes()
        verification = json.loads(raw)
        trial_results = {}
        for comparison in verification['comparisons']:
            arm = comparison['arm']
            trial_results[arm] = {}
            for phase in ['eval_initial', 'eval_final']:
                totals, record = aggregate(root, arm, phase)
                values[trial, arm, phase] = totals
                trial_results[arm][phase] = record
        trials[trial] = {'verification_sha256': hashlib.sha256(raw).hexdigest(),
                         'arms': trial_results}
    a = values['s32', 'joint_ungated', 'eval_final']
    b = values['pure_supervised', 'supervised_ungated', 'eval_final']
    differences = {k: a[k] - b[k] for k in a}
    reward = differences['expected_reward']
    assert reward > 0
    savings = -differences['expected_fee']
    assert reward == differences['expected_quality'] + savings
    return {'schema': 'hepta.ndu.paired-cost-posthoc-review.v1',
            's32_source_commit': '17c28d0dfea78ba8ad9a327ebbb569a525043a19',
            'pure_source_commit': '6c429d1bea22302e8fff67c7bb746d171682f005',
            'neural_calls': 0, 'new_training': False,
            'experiments_changed': False,
            'population_confidence_interval': False,
            'ce_decimal_values_are_outward_rounded_bounds': False,
            'strict_ce_intervals_source': 'The original interval.json files and independent review.',
            'decomposition_scope': 'Only the linear expected reward difference between the final '
                                   'ungated arms on the fixed eight-context dyadic law. This is not '
                                   'a causal or additive decomposition of entropic CE.',
            'logical_fee_is_actual_training_cost': False,
            'paired_ungated_s32_minus_pure': {
                'metrics': {k: report_value(v) for k, v in differences.items()},
                'fee_saving_fraction_of_expected_reward_difference': report_value(savings / reward),
                'quality_fraction_of_expected_reward_difference':
                    report_value(differences['expected_quality'] / reward)},
            'trials': trials}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--s32-originals', type=Path, required=True)
    parser.add_argument('--pure-originals', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(review(args.s32_originals, args.pure_originals),
                     ensure_ascii=False, indent=2, sort_keys=True))
