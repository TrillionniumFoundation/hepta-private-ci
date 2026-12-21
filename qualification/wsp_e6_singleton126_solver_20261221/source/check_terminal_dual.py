"""One fixed positive-part transform of the new saved dual, on original exact rows."""
import hashlib
import math
import struct
from fractions import Fraction as F
import numpy as np
import dual_bound_math as proof


def check(compiled, selected, domain, values, count, write, save, event, budget):
    if len(values) != 13984 or not all(math.isfinite(float(x)) for x in values):
        return dict(checked=False, excluded=False, reason='terminal_z_not_complete_finite_F64')
    count['terminal_dual_checks_started'] = 1
    event('TERMINAL_DUAL_EXACT_CHECK_INTENT', comparison_rows=13542)
    exact_z = [F.from_float(float(x)) for x in values[:13836]]
    lam = [proof.positive_part(x) for x in exact_z[:13542]]
    count['dual_F64_Fraction_values'] = len(exact_z)
    save('FIXED_NEW_POSITIVE_MULTIPLIERS.private.json.gz', [str(x) for x in lam])
    save('FIXED_NEW_MULTIPLIER_TRANSFORM.json', dict(
        rule='max(0, exact terminal F64); no normalization or threshold', comparison_rows=13542,
        positive=sum(x > 0 for x in lam), negative_clamped=sum(x < 0 for x in exact_z[:13542]),
        zeros=sum(x == 0 for x in lam), lower_box_arbitrary_split_words=[13542, 13689],
        upper_box_arbitrary_split_words=[13689, 13836], SOC_words_not_used=[13836, 13984],
        old_N0_multipliers_or_cached_c_old_reused=False))
    old_weights, old_h = {}, {}
    d_old = F(0)
    stream = hashlib.sha256()
    for index, ((origin, row, gid, target, competitor), rhs) in enumerate(
            zip(compiled['identities'], compiled['original_active_rhs'])):
        count['dual_old_rows_started'] = index + 1
        if index % 256 == 0:
            budget('new_dual_original_rows', index)
            event('DUAL_ORIGINAL_ROW_BATCH_INTENT', first=index, maximum_rows=min(256, 13165-index))
        key = (origin, gid)
        if key not in old_h:
            raw = compiled['old_H_words'] if origin == 0 else compiled['new_H_words']
            offset = 392*gid if origin == 0 else compiled['new_gid_offsets'][gid]
            old_h[key] = struct.unpack_from('<49d', raw, offset)
            old_weights[key] = [F(0)]*3
            count['dual_old_H_words_decoded'] = count.get('dual_old_H_words_decoded', 0) + 49
        h = old_h[key]
        expected = np.zeros(147, dtype='<f8')
        for action, sign in ((target, 1), (competitor, -1)):
            if action in (1, 2, 3):
                expected[49*(action-1):49*action] = sign*np.asarray(h, dtype='<f8')
                old_weights[key][action-1] += sign*lam[index]
        if not np.array_equal(expected, compiled['A'][index]):
            raise ValueError('original exact identity form differs from lossless dense row')
        d_old += lam[index]*rhs
        stream.update(('old|' + str(index) + '|' + str(lam[index]) + '|' + str(rhs) + '\n').encode())
        count['dual_old_RHS_products'] = index + 1
        count['dual_old_rows_completed'] = index + 1
    count['dual_old_dense_coefficient_numeric_checks'] = 13165*147
    c_old = [F(0)]*147
    for index, key in enumerate(old_weights):
        if index % 128 == 0:
            budget('new_dual_original_coefficient_aggregation', index)
            event('DUAL_ORIGINAL_COEFFICIENT_BATCH_INTENT', first_group=index)
        n = proof.add_form(c_old, [F.from_float(x) for x in old_h[key]], old_weights[key])
        count['dual_old_coefficient_products'] = count.get('dual_old_coefficient_products', 0) + n
        count['dual_old_coefficient_groups_completed'] = index + 1
    c_new, d_new = [F(0)]*147, F(0)
    cursor = 0
    for group in selected['groups']:
        budget('new_dual_selected_group', group['group'])
        weights = [F(0)]*3
        for item in group['comparisons']:
            if 'active_index' not in item:
                continue
            if item['active_index'] != cursor:
                raise ValueError('same selected conic row sequence required')
            count['dual_new_rows_started'] = cursor + 1
            weight = lam[13165+cursor]
            d_new += weight*item['rhs']
            for action, sign in ((item['target'], 1), (item['competitor'], -1)):
                if action in (1, 2, 3):
                    weights[action-1] += sign*weight
            stream.update(('new|' + str(cursor) + '|' + str(weight) + '|' + str(item['rhs']) + '\n').encode())
            cursor += 1
            count['dual_new_rows_completed'] = count['dual_new_RHS_products'] = cursor
        n = proof.add_form(c_new, group['h'], weights)
        count['dual_new_coefficient_products'] = count.get('dual_new_coefficient_products', 0) + n
        event('DUAL_SELECTED_GROUP_COMPLETED', group=group['group'])
    if cursor != 377 or count['dual_old_rows_completed'] != 13165:
        raise ValueError('complete original and selected weighted rows')
    if count.get('dual_old_coefficient_products', 0) + count.get('dual_new_coefficient_products', 0) > 1878072:
        raise ValueError('frozen coefficient-product upper bound exceeded')
    c, d = [x+y for x, y in zip(c_old, c_new)], d_old+d_new
    count['dual_support_batches_started'] = 1
    event('THREE_ORIGINAL_DOMAIN_SUPPORT_CHECKS_INTENT')
    checks, witness = proof.support_checks(c, d, domain['parent'], domain['eta'], domain['radius2'],
                                          exact_z[13542:13689], exact_z[13689:13836])
    excluded = any(x['contradiction'] for x in checks.values())
    witness.update(c_old=[str(x) for x in c_old], c_new=[str(x) for x in c_new],
                   d_old=str(d_old), d_new=str(d_new),
                   fixed_B_parent_distance_squared=str(domain['fixed_B_distance_squared']),
                   weighted_original_row_stream_sha256=stream.hexdigest(),
                   original_strict_selected_comparisons_relaxed_to_nonstrict=True,
                   original_positive_margins_unchanged=True, required_allowed_filter_inherited=True)
    save('EXACT_NEW_DUAL_WEIGHTED_SUPPORT.private.json', witness)
    count.update(dual_support_batches_completed=1, dual_support_checks_completed=3,
                 dual_support_center_products=147, dual_support_norm_products=294,
                 terminal_dual_checks_completed=1)
    event('TERMINAL_DUAL_EXACT_CHECK_COMPLETED', excluded=excluded)
    return dict(checked=True, excluded=excluded, checks=checks,
                full_state_required_allowed_safe_family_necessary_subset_only=True,
                floating_only_action_domain_or_general_NDU_excluded=False)
