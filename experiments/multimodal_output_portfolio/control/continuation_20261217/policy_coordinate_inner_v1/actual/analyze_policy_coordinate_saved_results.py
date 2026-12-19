#!/usr/bin/env python3
"""Descriptive audit of already saved candidates; no actor, optimizer, or core replay."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json

ROOT = Path('/tmp/hepta_ndu_20261217/policy_coordinate_inner_originals_60')
OUT = Path('/tmp/hepta_ndu_20261217/POLICY_COORDINATE_SAVED_RESULTS_ANALYSIS.json')

def fp(value):
    return F(int(value[0]), int(value[1]))

def fq(value):
    return F(int(value['numerator']), int(value['denominator']))

def bounds(interval):
    return tuple(fq(interval['ce_interval'][key]) for key in ('lower', 'upper'))

def pair(value):
    return [str(value.numerator), str(value.denominator)]

def displayed(value):
    return {'exact': pair(value), 'decimal_display': float(value)}

def group(coordinate):
    if coordinate >= 110:
        return 'bias'
    column = coordinate % 22
    return 'state_h16' if column < 16 else ('budget2' if column < 18 else 'constant_mask4')

def main():
    manifest = json.loads((ROOT / 'ARTIFACT_MANIFEST.json').read_text())
    def read(name):
        raw = (ROOT / name).read_bytes()
        pin = manifest['files'][name]
        assert len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256']
        return raw
    selection = json.loads(read('selection.json'))
    evaluation = json.loads(read('evaluation.json'))
    assert not selection['evaluation_used'] and not evaluation['used_for_selection']
    assert evaluation['selection_sha256'] == manifest['files']['selection.json']['sha256']
    candidates = [json.loads(line) for i in range(23)
                  for line in read('candidates_%02d.jsonl' % i).splitlines()]
    assert len(candidates) == 920 and [row['index'] for row in candidates] == list(range(920))
    assert all(row['status'] == 'evaluated' for row in candidates)
    base = selection['baseline']
    base_bounds = bounds(base['interval'])
    groups = {}
    for name in ('state_h16', 'budget2', 'constant_mask4', 'bias'):
        rows = [row for row in candidates if group(row['coordinate']) == name]
        incumbent = {'index': None, 'coordinate': None, 'interval': base['interval']}
        for row in rows:
            if bounds(row['interval'])[0] - bounds(incumbent['interval'])[1] > F(1, 2**32):
                incumbent = row
        lower, upper = bounds(incumbent['interval'])
        groups[name] = {
            'candidate_count': len(rows),
            'distinct_saved_count_laws': len({row['all_584_leaf_counts_sha256'] for row in rows}),
            'candidates_with_changed_node_counts': sum(bool(row['changed_node_positions']) for row in rows),
            'candidates_with_strict_direct_gain_over_baseline': sum(
                bounds(row['interval'])[0] - base_bounds[1] > F(1, 2**32) for row in rows),
            'posthoc_train_only_strict_scan_index': incumbent['index'],
            'coordinate': incumbent['coordinate'],
            'CE_interval_exact': [pair(lower), pair(upper)],
            'CE_midpoint_decimal_display': float((lower + upper) / 2),
            'unquantized_gain_lower': displayed(lower - base_bounds[1] - F(1, 2**32)),
            'changed_positions_of_descriptive_incumbent': incumbent.get('changed_node_positions', []),
            'used_to_change_selection': False,
            'new_evaluation_of_subgroup_candidate_performed': False,
        }
    comparisons = {}
    for split, methods in (
        ('train', {name: selection[name] for name in ('baseline', 'best_all_policy', 'best_bias_update')}),
        ('evaluation', evaluation['methods']),
    ):
        old = methods['baseline']
        old_low, old_high = bounds(old['interval'])
        old_q = old['qualities_and_cost']
        comparisons[split] = {}
        for label, method in methods.items():
            lower, upper = bounds(method['interval'])
            q = method['qualities_and_cost']
            assert q['fixed_mu_quality'] == old_q['fixed_mu_quality']
            quality_change = [fp(v) - fp(u) for u, v in zip(
                old_q['policy_weighted_quality'], q['policy_weighted_quality'])]
            fee_change = fp(q['policy_weighted_fee']) - fp(old_q['policy_weighted_fee'])
            net_change = fp(q['policy_weighted_net_reward']) - fp(old_q['policy_weighted_net_reward'])
            gross_change = net_change + fee_change
            delta_low, delta_high = lower - old_high, upper - old_low
            risk_reduction_interval = (delta_low - net_change, delta_high - net_change)
            assert gross_change - fee_change + risk_reduction_interval[0] == delta_low
            assert gross_change - fee_change + risk_reduction_interval[1] == delta_high
            item = {
                'CE_interval_exact': [pair(lower), pair(upper)],
                'CE_midpoint_decimal_display': float((lower + upper) / 2),
                'CE_change_interval_exact': [pair(delta_low), pair(delta_high)],
                'unquantized_strict_gain_lower': displayed(delta_low - F(1, 2**32)),
                'weighted_quality': [displayed(fp(v)) for v in q['policy_weighted_quality']],
                'weighted_quality_change': [displayed(v) for v in quality_change],
                'weighted_fee': displayed(fp(q['policy_weighted_fee'])),
                'expected_net_reward': displayed(fp(q['policy_weighted_net_reward'])),
                'fee_change': displayed(fee_change),
                'gross_utility_change_defined_as_net_plus_fee': displayed(gross_change),
                'quantized_CE_accounting_residual_reduction_interval': [pair(v) for v in risk_reduction_interval],
                'accounting_identity_is_not_causal_decomposition': True,
                'fixed_mu_equal_to_baseline': True,
                'strict_positive_B_passed': False,
            }
            if split == 'evaluation':
                old_contexts = {x['video_id']: x for x in old['per_context']}
                per_context = []
                for context in method['per_context']:
                    prior = old_contexts[context['video_id']]
                    deltas = [fp(v) - fp(u) for u, v in zip(
                        prior['policy_weighted_quality'], context['policy_weighted_quality'])]
                    per_context.append({'video_id': context['video_id'],
                                        'quality_change': [displayed(v) for v in deltas]})
                item['per_context_quality_change'] = per_context
                item['contexts_with_text_quality_decline'] = [
                    x['video_id'] for x in per_context if fp(x['quality_change'][0]['exact']) < 0]
            comparisons[split][label] = item
    bias = bounds(evaluation['methods']['best_bias_update']['interval'])
    selected = bounds(evaluation['methods']['best_all_policy']['interval'])
    gap = (bias[0] - selected[1], bias[1] - selected[0])
    result = {
        'schema': 'hepta.policy-coordinate.saved-data-analysis.v1',
        'source_archive_sha256': '658aec5d4b577c7f0785ebb5b6342e426428b278986efb90c2329dbf16e3ec3d',
        'candidate_count': 920, 'train_unique_laws': len({x['all_584_leaf_counts_sha256'] for x in candidates}),
        'recorded_selection_unchanged': 855, 'recorded_bias_comparator_unchanged': 919,
        'groups': groups, 'comparisons': comparisons,
        'eval_bias_minus_selected_CE_interval': [pair(v) for v in gap],
        'eval_bias_minus_selected_unquantized_lower': displayed(gap[0] - F(1, 2**32)),
        'posthoc_train_subgroup_census': True,
        'actor_or_model_or_interval_core_executed': False,
        'new_candidates_or_evaluation_methods_created': False,
        'continuous_population_or_shared_class_global_optimality_claimed': False,
        'reader_history': 'An initial display-only query indexed an empty changed_node_positions list; it was corrected to display null for empty lists. No scientific computation was replayed.',
    }
    with OUT.open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps({'groups': {k: {x: v[x] for x in ('candidate_count',
        'candidates_with_strict_direct_gain_over_baseline', 'posthoc_train_only_strict_scan_index',
        'CE_midpoint_decimal_display')} for k, v in groups.items()},
        'eval_bias_minus_selected_unquantized_lower': float(gap[0] - F(1, 2**32)),
        'selected_eval_text_change': comparisons['evaluation']['best_all_policy']['weighted_quality_change'][0],
        'report': str(OUT)}, indent=2))

if __name__ == '__main__':
    main()
