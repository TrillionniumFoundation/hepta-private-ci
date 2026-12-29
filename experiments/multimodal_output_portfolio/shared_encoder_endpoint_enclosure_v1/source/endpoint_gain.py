"""All fixed endpoint comparisons; an overlapping bound is retained as unknown."""
from itertools import combinations


def bounds(value):
    if value['denominator_power_of_two'] != 160:
        raise ValueError('fixed P160 wire required')
    lo, hi = int(value['lower_integer']), int(value['upper_integer'])
    if lo > hi:
        raise ValueError('nonempty interval required')
    return lo, hi


def wire(lo, hi, work):
    work.hit('gain_interval', lo, hi)
    if lo > hi:
        raise ValueError('invalid gain enclosure')
    return {'lower_integer': str(lo), 'upper_integer': str(hi),
            'denominator_power_of_two': 160}


def sign(lo, hi):
    if lo > 0:
        return 'strictly_positive'
    if hi < 0:
        return 'strictly_negative'
    if lo == 0 and hi == 0:
        return 'exactly_zero'
    return 'undetermined_overlap_or_endpoint_zero'


def compare(old, new, work):
    old_lo, old_hi = bounds(old['value'])
    new_lo, new_hi = bounds(new['value'])
    old_gamma = bounds(old['full_support_gap'])[1]
    new_gamma = bounds(new['full_support_gap'])[1]
    if old_gamma < 0 or new_gamma < 0:
        raise ValueError('nonnegative support upper required')
    saved_lo, saved_hi = new_lo-old_hi, new_hi-old_lo
    optimized_lo = new_lo-old_hi-old_gamma
    optimized_hi = new_hi+new_gamma-old_lo
    work.hit('comparison_arithmetic', old_gamma, new_gamma, saved_lo, saved_hi,
             optimized_lo, optimized_hi)
    return {
        'complete': True,
        'saved_policy_difference': wire(saved_lo, saved_hi, work),
        'saved_policy_classification': sign(saved_lo, saved_hi),
        'saved_policy_strict_increase': saved_lo > 0,
        'optimized_value_difference': wire(optimized_lo, optimized_hi, work),
        'optimized_value_classification': sign(optimized_lo, optimized_hi),
        'optimized_value_strict_increase': optimized_lo > 0,
        'old_optimization_upper': wire(old_hi+old_gamma, old_hi+old_gamma, work),
        'new_saved_policy_lower': wire(new_lo, new_lo, work),
        'old_gamma_upper_integer': str(old_gamma),
        'new_gamma_upper_integer': str(new_gamma),
        'criterion': 'L_new > U_old + Gamma_old_upper; strict integer comparison, no tuned tolerance',
        'scope': 'fixed public context target at saved dyadic states; no real generator calibration or shared-theta global optimization claim',
    }


def average(rows, work):
    if len(rows) != 2:
        raise ValueError('exactly two original contexts per split')
    value_rows = [bounds(row['value']) for row in rows]
    gamma_rows = [bounds(row['full_support_gap']) for row in rows]
    low = sum(row[0] for row in value_rows) // 2
    high = -((-sum(row[1] for row in value_rows)) // 2)
    gamma_high = -((-sum(row[1] for row in gamma_rows)) // 2)
    work.hit('two_context_mean', low, high, gamma_high)
    return {'value': wire(low, high, work),
            'full_support_gap': wire(0, gamma_high, work),
            'context_weights': {'numerators': [1, 1], 'denominator': 2}}


def all_comparisons(menu, endpoints, work, allow_compute):
    by_key = {(c['seed'], c['arm'], c['context_id']): c['id'] for c in menu['cases']}
    pairs = list(combinations(menu['state_order'], 2))
    if len(pairs) != 10:
        raise ValueError('all ten fixed state pairs')
    rows, split_rows = [], []
    for seed in (34101, 34102):
        for old_arm, new_arm in pairs:
            for context_id in menu['context_order']:
                old_id = by_key[seed, old_arm, context_id]
                new_id = by_key[seed, new_arm, context_id]
                row = {'seed': seed, 'old_state': old_arm, 'new_state': new_arm,
                       'context_id': context_id, 'old_case': old_id, 'new_case': new_id,
                       'complete': False, 'status': 'not_computed_after_incomplete_menu'}
                if allow_compute:
                    row.update(compare(endpoints[old_id], endpoints[new_id], work))
                    row['status'] = 'computed_fixed_pair'
                rows.append(row)
            for split, context_ids in [('train', menu['context_order'][:2]),
                                        ('eval', menu['context_order'][2:])]:
                old_ids = [by_key[seed, old_arm, cid] for cid in context_ids]
                new_ids = [by_key[seed, new_arm, cid] for cid in context_ids]
                row = {'seed': seed, 'split': split, 'old_state': old_arm, 'new_state': new_arm,
                       'context_ids': context_ids, 'old_cases': old_ids, 'new_cases': new_ids,
                       'complete': False, 'status': 'not_computed_after_incomplete_menu',
                       'optimized_scope': 'equal mean of context-wise maxima over Q, not a jointly fitted shared policy class'}
                if allow_compute:
                    old = average([endpoints[cid] for cid in old_ids], work)
                    new = average([endpoints[cid] for cid in new_ids], work)
                    row.update(compare(old, new, work))
                    row['old_mean'], row['new_mean'] = old, new
                    row['status'] = 'computed_fixed_pair'
                split_rows.append(row)
    if len(rows) != 80 or len(split_rows) != 40:
        raise ValueError('complete fixed comparison inventory')
    return {'schema': 'ndu.shared-endpoint.gain-comparisons.v1',
            'complete': allow_compute,
            'all_original_arms_retained': True, 'outcome_selection': False,
            'case_rows': rows, 'split_rows': split_rows,
            'new_training_or_control_solves': 0,
            'same_theta_scope': 'only the original common initial parameters are word-equal; final states belong to different parameter points',
            'unavailable_scope': None if allow_compute else
                'No new comparison arithmetic after a failed or incomplete endpoint menu; completed endpoint outputs remain available.'}
