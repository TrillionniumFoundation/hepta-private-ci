"""Positive-probability same-budget state-dependent exposure witnesses."""
from fractions import Fraction as F
import gc_contract as G
import jw_exact as X
import ds_contract as C


def inspect_row(row, profile, retain, gate):
    policy = profile['chosen_policy']
    C.need(set(policy) == set(row.nodes), 'Full chosen policy, including unvisited states')
    mass = {'root': F(1)}
    stack = ['root']
    eligible, visited = [], []
    while stack:
        gate()
        key = stack.pop()
        node, reach, action = row.nodes[key], mass[key], policy[key]
        C.need(reach > 0 and key not in visited, 'Unique positive-probability history, no state merging')
        visited.append(key)
        if action == 'stop':
            continue
        if action == 'reset':
            child = node['children']['reset']
            C.need(child is not None and child not in mass, 'One selected fuel-decreasing reset')
            mass[child] = reach
            stack.append(child)
            continue
        C.need(action.startswith('flow:'), 'Chosen flow carries an actual registered share')
        share_id = action.split(':', 1)[1]
        ids = node['children']['flows'][share_id]
        p = tuple(X.unpair(v) for v in row.signals[key]['value']['law']['p'])
        C.need(len(ids) == len(p) == 16 and sum(p) == 1 and min(p) > 0, 'Complete positive conditional law')
        if node['remaining_flows'] == 1:
            edges = []
            for atom, child in enumerate(ids):
                edge = row.edges[child]
                C.need(edge['share_id'] == share_id and edge['atom'] == atom, 'Same actual share/atom edge')
                edges.append({'atom': atom, 'probability': X.pair(p[atom]), 'child_key': child,
                    'child_identity': row.nodes[child]['identity'], 'complete_child_receipt': row.refs[child],
                    'held_words': tuple(X.word(float(edge['physics']['held'][0, j])) for j in range(5)),
                    'complete_physics_receipt': row.nodes[child]['last_transition']['physics_receipt']})
            eligible.append({'key': key, 'parent_identity': node['identity'], 'share_id': share_id,
                'probability': X.pair(reach), 'physical_depth': node['physical_ticks'],
                'cash': X.pair(node['cash']), 'remaining_flows': node['remaining_flows'],
                'remaining_resets': node['remaining_resets'], 'entry_paid': node['entry_paid'],
                'history': node['history'], 'all_sixteen_actual_successors': tuple(edges)})
        for child, probability in zip(ids, p):
            C.need(child not in mass, 'No duplicate successor shortcut')
            mass[child] = X.bounded(reach * probability)
            stack.append(child)
    witnesses = []
    def quota(x):
        return (x['physical_depth'], X.unpair(x['cash']), x['remaining_flows'], x['remaining_resets'], x['entry_paid'])
    for i, left in enumerate(eligible):
        for right in eligible[i + 1:]:
            if quota(left) == quota(right) and left['share_id'] != right['share_id']:
                witnesses.append({'left': left, 'right': right})
    record = {'schema': 'ndu.dynamic-share.reachable-witness-row.v1', 'row': row.index,
        'policy_receipt': profile['receipt'], 'positive_reach_probabilities': {k: X.pair(v) for k, v in mass.items()},
        'eligible_flow_states': tuple(eligible), 'same_budget_different_share_witnesses': tuple(witnesses),
        'found': bool(witnesses), 'uses_future_event_to_choose_share': False,
        'stop_reset_are_offline_oracle_selected': True}
    return {'value': record, 'receipt': G.keep(retain, 'ds.complete_dynamic_witness_row', record)}


def inspect(rows, values, retain, gate):
    checks = tuple(inspect_row(row, profiles['dynamic'], retain, gate)
                   for row, profiles in zip(rows, values['profiles']))
    found = any(v['value']['found'] for v in checks)
    strict = values['value']['strict_value_separation']
    static_better = values['value']['strict_static_policy_advantage']
    status = ('STRICT_DYNAMIC_GRID_GAIN' if strict and found else 'STRICT_STATIC_POLICY_ADVANTAGE'
              if static_better else 'NO_STATE_DEPENDENT_SHARE_WITNESS' if not found else 'UNKNOWN_VALUE_NONSEPARATION')
    record = {'schema': 'ndu.dynamic-share.combined-finite-qualification.v1', 'status': status,
        'complete_comparison_receipt': values['receipt'], 'witness_rows': checks,
        'strict_dynamic_own_value_above_all_nine_static_envelopes': strict,
        'same_request_same_budget_state_dependent_share_witness': found,
        'strict_static_policy_advantage': static_better,
        'strict_dynamic_gain': bool(strict and found), 'online_target_free_controller_claimed': False,
        'fixed_W_and_head': True, 'foundation_training_or_continuous_simplex_optimum': False}
    return {'value': record, 'receipt': G.keep(retain, 'ds.complete_finite_qualification', record)}
