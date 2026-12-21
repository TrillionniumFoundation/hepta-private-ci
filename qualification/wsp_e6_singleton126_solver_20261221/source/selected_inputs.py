"""Admit the independently checked N0 subset without rebuilding full state groups."""
import gzip
import hashlib
import json
from fractions import Fraction as F
import target_rows


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def load(data, protocol, count, event):
    count['selected_binding_started'] = 1
    event('SELECTED_BINDING_INTENT', groups=126, comparisons=479)
    prior = json.loads(data['N0_PROTOCOL'])
    result = json.loads(data['N0_RESULT'])
    parent = json.loads(data['N0_PARENT'])
    review = json.loads(data['N0_REVIEW'])
    key = 'wsp4f65-singleton126-cached-dual-20261221-v1'
    need(prior['scientific_key'] == result['scientific_key'] == parent['key'] == key,
         'same completed N0 scientific key')
    need(prior['review_complete'] is True and result['scientific_completed'] is True
         and type(result['exit_code']) is int and result['exit_code'] == 0
         and result['status'] == 'FIXED_SAVED_MULTIPLIER_NOT_PROVEN'
         and result['strict_support_contradiction'] is False,
         'original unproved N0 result retained')
    need(parent['work_accounting'] == 'complete_result_and_durable_intents'
         and parent['child_reaped'] is True and parent['exit_code'] == 0
         and parent['protocol_sha256'] == pin(data['N0_PROTOCOL'])['sha256'],
         'complete original parent and protocol identity')
    need(review['status'] == 'PASS_INDEPENDENT_N0_INCONCLUSIVE_SAVED_SUBSET'
         and review['all147_new_coefficients_and_RHS_independently_reconstructed'] is True
         and review['all_three_exact_support_checks_match'] is True
         and review['scientific_result_sha256'] == pin(data['N0_RESULT'])['sha256']
         and review['scientific_parent_sha256'] == pin(data['N0_PARENT'])['sha256'],
         'exact independent completed N0 review')
    need(prior['shared_inputs']['shared_parameters']['sha256'] ==
         protocol['shared_inputs']['SHARED_PARAMETERS.f64le']['sha256'],
         'same original parameter identity across N0 and N1')
    rp = {x['name']: {k: x[k] for k in ('bytes', 'sha256')} for x in result['artifacts']}
    pp = {x['name']: {k: x[k] for k in ('bytes', 'sha256')} for x in parent['artifacts']}
    for role, name in [('N0_GROUPS', 'SELECTED_WEIGHTED_GROUPS.private.json.gz'),
                       ('N0_SELECTION', 'FIXED_SINGLETON_SELECTION.private.json')]:
        need(pin(data[role]) == rp[name] == pp[name], 'complete original subset bytes ' + role)
    groups = json.loads(gzip.decompress(data['N0_GROUPS']))
    selection = json.loads(data['N0_SELECTION'])['groups']
    need(type(groups) is list and len(groups) == len(selection) == 126, 'all 126 saved groups')
    need([x['group'] for x in groups] == sorted(set(x['group'] for x in groups)),
         'original increasing group IDs without replacement')
    active, constants, admitted, all_rows = [], [], [], []
    strict_count = 0
    for group, identity in zip(groups, selection):
        gid, target = group['group'], group['target']
        key_raw = bytes.fromhex(group['complete_group_key_hex'])
        need(len(key_raw) == 406 and all(x in (0, 1) for x in key_raw[384:390]),
             'exact H48+mask+terminal key')
        mask = group['full_safe_mask']
        legal = [a for a, flag in enumerate(key_raw[384:390]) if flag]
        need(type(target) is int and target in legal and mask == 1 << target
             and group['original_R3_action'] == target and group['e6_action'] != target,
             'original singleton target and rejected e6 action')
        need(identity == dict(group=gid, target=target, old_action=target,
             e6_action=group['e6_action'], allowed_mask=mask, rows=group['rows'],
             key_sha256=hashlib.sha256(key_raw).hexdigest()), 'full N0 selection identity')
        need(group['rows'] == sorted(set(group['rows'])) and group['rows']
             and all(type(i) is int and 0 <= i < 76984 for i in group['rows']),
             'nonempty original state membership')
        all_rows.extend(group['rows'])
        h = target_rows.hidden_fractions(key_raw)
        fixed = target_rows.fixed_scores(key_raw)
        count['selected_H49_Fraction_values'] = count.get('selected_H49_Fraction_values', 0) + 49
        count['selected_terminal_Fraction_values'] = count.get('selected_terminal_Fraction_values', 0) + 2
        competitors = [a for a in legal if a != target]
        need([x['competitor'] for x in group['comparisons']] == competitors,
             'all legal pairwise competitors in original order')
        admitted_group = dict(group=gid, target=target, h=h, fixed=fixed, key=key_raw,
                              rows=group['rows'], comparisons=[])
        for saved, competitor in zip(group['comparisons'], competitors):
            strict = competitor < target
            strict_count += strict
            need(saved['group'] == gid and saved['target'] == target
                 and type(saved['strict']) is bool and saved['strict'] == strict,
                 'original strict/tie metadata')
            item = dict(group=gid, target=target, competitor=competitor, strict=strict,
                        original_active_index=saved['active_index'])
            if target in fixed and competitor in fixed:
                margin = fixed[target] - fixed[competitor]
                need(saved['active_index'] is None and (margin > 0 if strict else margin >= 0),
                     'original selected constant and strict/tie gate')
                item['margin'] = margin
                constants.append(item)
            else:
                rhs = fixed.get(competitor, F(0)) - fixed.get(target, F(0))
                need(type(saved['active_index']) is int and 0 <= saved['active_index'] < 63733
                     and rhs == F(saved['original_unstrengthened_rhs_exact']),
                     'original unstrengthened RHS and active identity')
                item.update(rhs=rhs, h=h, active_index=len(active))
                active.append(item)
            admitted_group['comparisons'].append(item)
        admitted.append(admitted_group)
    need((len(active), len(constants), strict_count, len(all_rows), len(set(all_rows))) ==
         (377, 102, 300, 179, 179), 'complete admitted subset coverage')
    count.update(selected_binding_completed=1, selected_groups=126,
                 selected_original_states=179, selected_comparisons=479,
                 selected_active_rows=377, selected_constant_predicates_checked=102,
                 selected_strict_metadata=300)
    event('SELECTED_BINDING_COMPLETED', groups=126, active=377, constants=102)
    return dict(groups=admitted, active=active, constants=constants,
                required_allowed_filter_inherited=True)
