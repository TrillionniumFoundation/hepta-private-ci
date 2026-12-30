"""Different saved-table implementation of the sufficient policy induction.

No constructor import, root search, policy evaluation, or new risk point.
All lower and optimal-Q upper inputs must already have passed td_verify.
"""
import td_contract as C
from td_exact import ends, unpair


def verify(graphs, reports, record):
    kinds = ('original_own_policy', 'feasible_witness')
    names = [g['endpoint'] for g in graphs]
    caps = {'nodes': C.MAX_POLICY_NODES, 'margin_differences': C.MAX_POLICY_MARGINS,
        'selected_child_links': C.MAX_POLICY_LINKS, 'reachable_nodes': C.MAX_POLICY_NODES,
        'rational_order_comparisons': C.MAX_POLICY_COMPARISONS}
    counts = {k: 0 for k in caps}
    C.need(record['schema'] == C.PROFILE + '.selected-policy-optimality'
        and record['completed_endpoints'] == names
        and [r['endpoint'] for r in reports] == names
        and set(record['endpoint_rows']) == set(names)
        and record['hard_caps'] == caps, 'All actual endpoints and fixed finite-table caps')
    for ep, answer in zip(graphs, reports):
        saved_rows = record['endpoint_rows'][ep['endpoint']]
        C.need(len(saved_rows) == len(ep['rows']) == len(answer['rows']) == 2,
            'No missing row in either policy family')
        for row, values, records in zip(ep['rows'], answer['rows'], saved_rows):
            C.need(set(records) == set(kinds), 'Original policy and new feasible witness are both preserved')
            for kind in kinds:
                fixed, optimal, out = values[kind], values['optimal'], records[kind]
                C.need(out['endpoint'] == ep['endpoint'] and type(out['row']) is int and out['row'] == row['row']
                    and out['W_sha256'] == row['W_sha256'] and out['policy_kind'] == kind
                    and out['policy'] == fixed['policy']
                    and set(out['nodes']) == set(row['nodes']),
                    'The exact previously checked policy at every actual node')
                proven, strict, minimum, destinations = {}, {}, {}, {}
                for key in sorted(row['nodes'], key=lambda k: (row['nodes'][k]['rank'], k)):
                    counts['nodes'] += 1
                    n, r = row['nodes'][key], out['nodes'][key]
                    action = fixed['policy'][key]
                    if action == 'stop':
                        child_keys = ()
                    elif action == 'flow':
                        child_keys = tuple(n['children']['flow'])
                    else:
                        C.need(action == 'reset', 'Only original legal actions')
                        child_keys = (n['children']['reset'],)
                    C.need(n['legal'][action] and all(k in proven for k in child_keys),
                        'Every selected actual child has a strictly earlier proof position')
                    destinations[key] = child_keys
                    counts['selected_child_links'] += len(child_keys)
                    child_ok = all(proven[k] for k in child_keys)
                    C.need(r['node_identity'] == n['identity'] and type(r['rank']) is int and r['rank'] == n['rank']
                        and r['selected_action'] == action
                        and unpair(r['selected_policy_value_lower']) == ends(fixed['nodes'][key]['value'])[0]
                        and r['all_selected_children_proved_optimal'] is child_ok
                        and len(r['selected_children']) == len(child_keys),
                        'Own lower and every selected child are bound to their saved values')
                    for k, child in zip(child_keys, r['selected_children']):
                        C.need(set(child) == {'key', 'node_identity', 'policy_proved_optimal'}
                            and child['key'] == k and child['node_identity'] == row['nodes'][k]['identity']
                            and child['policy_proved_optimal'] is proven[k],
                            'Each selected branch cites its independently derived child status')
                    competitors = [a for a in C.ACTIONS if n['legal'][a] and a != action]
                    C.need(len(r['other_legal_actions']) == len(competitors),
                        'Every other legal action, not a selected-only comparison')
                    margins = []
                    for a, item in zip(competitors, r['other_legal_actions']):
                        upper = ends(optimal['nodes'][key]['Q'][a])[1]
                        margin = ends(fixed['nodes'][key]['value'])[0] - upper
                        counts['margin_differences'] += 1
                        margins.append(margin)
                        C.need(set(item) == {'other_action', 'all_options_optimal_Q_upper',
                            'selected_own_policy_lower_minus_other_optimal_upper'}
                            and item['other_action'] == a
                            and unpair(item['all_options_optimal_Q_upper']) == upper
                            and unpair(item['selected_own_policy_lower_minus_other_optimal_upper']) == margin,
                            'Exact own-policy lower minus the complete other-action optimal upper')
                    if competitors:
                        counts['rational_order_comparisons'] += len(margins) - 1 + 2
                        m = min(margins)
                        ok, unique = child_ok and m >= 0, child_ok and m > 0
                        why = ([] if child_ok else ['SELECTED_CHILD_POLICY_NOT_PROVED_OPTIMAL'])
                        if m < 0:
                            why.append('OTHER_ACTION_INTERVAL_NOT_SEPARATED')
                        status = 'PROVED_FINITE_POLICY_OPTIMAL' if ok else 'UNKNOWN_FROM_SAVED_BOUNDS'
                        C.need(unpair(r['minimum_margin']) == m, 'Minimum comparison margin')
                    else:
                        C.need(action == 'stop' and child_keys == () and r['minimum_margin'] is None,
                            'Only legal Stop has no numerical comparison margin')
                        m, ok, unique, why, status = None, True, False, [], 'TRIVIAL_ONLY_LEGAL_STOP'
                    proven[key], strict[key], minimum[key] = ok, unique, m
                    C.need(r['policy_proved_optimal'] is ok
                        and r['current_action_strictly_unique'] is unique
                        and r['status'] == status and r['unclosed_reasons'] == why
                        and r['selected_own_policy_upper_used_as_optimal_upper'] is False,
                        'Only child-complete nonnegative margin closes a policy; strict requires positive margin')
                    C.need(all(counts[k] <= caps[k] for k in caps), 'Bounded proof-table work')
                reachable, todo = [], ['root']
                while todo:
                    k = todo.pop()
                    C.need(k not in reachable, 'Complete selected history traversal without duplicate nodes')
                    reachable.append(k)
                    todo.extend(reversed(destinations[k]))
                counts['reachable_nodes'] += len(reachable)
                positive = [minimum[k] for k in reachable if strict[k]]
                required = [minimum[k] for k in reachable if minimum[k] is not None]
                counts['rational_order_comparisons'] += max(0, len(positive) - 1) + max(0, len(required) - 1)
                for field, items in (('minimum_strict_margin', positive), ('minimum_required_margin', required)):
                    C.need((out[field] is None if not items else unpair(out[field]) == min(items)),
                        'Exact finite minimum; absent comparisons stay null')
                all_closed = all(proven[k] for k in reachable)
                C.need(out['selected_reachable_keys'] == reachable
                    and out['unclosed_reachable_nodes'] == [k for k in reachable if not proven[k]]
                    and out['root_policy_proved_optimal'] is proven['root']
                    and out['root_action_strictly_unique'] is strict['root']
                    and out['all_selected_reachable_node_policies_proved_optimal'] is all_closed
                    and proven['root'] == all_closed,
                    'Every actually selected positive-probability branch participates in the root proof')
                C.need(out['root_policy_value_interval'] == fixed['root']
                    and out['root_node_policy_value_interval'] == fixed['nodes']['root']['value']
                    and unpair(out['root_common_fee_subtracted_once']) == row['fees']['root']
                    and out['minimum_strict_margin_scope'] == 'only_reachable_nodes_proved_strict_with_competitors'
                    and out['only_stop_margin_is_null'] is True
                    and out['full_policy_uniqueness_claimed'] is False
                    and out['hard_codec_IEEE_or_primitive_VJP_derivative_qualification_claimed'] is False,
                    'The unchanged common fee and limited mathematical conclusion')
    C.need(all(type(v) is int and 0 <= v <= caps[k] for k, v in counts.items())
        and set(record['counts']) == set(counts)
        and all(type(v) is int for v in record['counts'].values())
        and record['counts'] == counts and record['new_risk_points'] == 0
        and type(record['new_risk_points']) is int
        and type(record['counted_arithmetic_subtractions']) is int
        and record['counted_arithmetic_subtractions'] == counts['margin_differences']
        and record['induction_uses_complete_other_action_optimal_uppers'] is True
        and record['unknown_does_not_assert_suboptimality'] is True
        and record['original_owner_or_acceptance_changed'] is False
        and record['new_actor_or_gradient_qualification'] is False,
        'Finite exact comparison counts and no new policy/gradient or risk evaluation')
    return {'all_selected_policy_induction_records_checked': True,
        'counts': counts, 'new_risk_enclosures': 0,
        'derivative_or_IEEE_codec_qualification_claimed': False}
