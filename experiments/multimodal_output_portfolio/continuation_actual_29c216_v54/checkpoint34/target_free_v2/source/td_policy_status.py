"""Sufficient finite-policy optimality conditions using existing saved bounds.

No risk point or policy search is added. UNKNOWN means these interval and
child-induction conditions do not prove optimality, not that a policy is bad.
"""
import td_contract as C
from td_exact import ends, pair, unpair
from td_graph import validate

KINDS = ('original_own_policy', 'feasible_witness')


class Counts:
    LIMITS = {'nodes': C.MAX_POLICY_NODES, 'margin_differences': C.MAX_POLICY_MARGINS,
        'selected_child_links': C.MAX_POLICY_LINKS,
        'reachable_nodes': C.MAX_POLICY_NODES,
        'rational_order_comparisons': C.MAX_POLICY_COMPARISONS}

    def __init__(self, check):
        self.check = check
        self.counts = {k: 0 for k in self.LIMITS}

    def bump(self, key):
        self.check()
        self.counts[key] += 1
        C.need(self.counts[key] <= self.LIMITS[key], 'Finite policy-table ' + key + ' cap')

    def minimum(self, values):
        if not values:
            return None
        answer = values[0]
        for value in values[1:]:
            self.bump('rational_order_comparisons')
            if value < answer:
                answer = value
        return answer


def one(row, fixed, optimal, kind, arithmetic, counts):
    result = {}
    for key in validate(row):
        counts.bump('nodes')
        node = row['nodes'][key]
        action = fixed['policy'][key]
        C.need(fixed['nodes'][key]['action'] == action and node['legal'][action],
            'This already evaluated complete feasible policy')
        child_keys = (() if action == 'stop' else node['children']['flow']
            if action == 'flow' else (node['children']['reset'],))
        children = []
        for child in child_keys:
            counts.bump('selected_child_links')
            C.need(child in result, 'Selected child has lower actual rank')
            children.append({'key': child, 'node_identity': row['nodes'][child]['identity'],
                'policy_proved_optimal': result[child]['policy_proved_optimal']})
        child_closed = all(x['policy_proved_optimal'] for x in children)
        lower = ends(fixed['nodes'][key]['value'])[0]
        others = [a for a in C.ACTIONS if node['legal'][a] and a != action]
        comparisons = []
        margins = []
        for alternative in others:
            upper = ends(optimal['nodes'][key]['Q'][alternative])[1]
            counts.bump('margin_differences')
            margin = arithmetic.sub(lower, upper)
            margins.append(margin)
            comparisons.append({'other_action': alternative,
                'all_options_optimal_Q_upper': pair(upper),
                'selected_own_policy_lower_minus_other_optimal_upper': pair(margin)})
        margin = counts.minimum(margins)
        if not others:
            C.need(action == 'stop' and not children, 'The sole legal action is Stop')
            closed, strict = True, False
            status = 'TRIVIAL_ONLY_LEGAL_STOP'
            reasons = []
        else:
            counts.bump('rational_order_comparisons')
            nonnegative = margin >= 0
            counts.bump('rational_order_comparisons')
            positive = margin > 0
            closed = child_closed and nonnegative
            strict = closed and positive
            reasons = ([] if child_closed else ['SELECTED_CHILD_POLICY_NOT_PROVED_OPTIMAL'])
            if not nonnegative:
                reasons.append('OTHER_ACTION_INTERVAL_NOT_SEPARATED')
            status = 'PROVED_FINITE_POLICY_OPTIMAL' if closed else 'UNKNOWN_FROM_SAVED_BOUNDS'
        result[key] = {'node_identity': node['identity'], 'rank': node['rank'],
            'selected_action': action, 'selected_policy_value_lower': pair(lower),
            'selected_children': children, 'all_selected_children_proved_optimal': child_closed,
            'other_legal_actions': comparisons,
            'minimum_margin': None if margin is None else pair(margin),
            'policy_proved_optimal': closed,
            'current_action_strictly_unique': strict,
            'status': status, 'unclosed_reasons': reasons,
            'selected_own_policy_upper_used_as_optimal_upper': False}
    reachable = []
    stack = ['root']
    while stack:
        key = stack.pop()
        C.need(key not in reachable, 'Actual history tree has no selected-path merging')
        counts.bump('reachable_nodes')
        reachable.append(key)
        stack.extend(reversed([x['key'] for x in result[key]['selected_children']]))
    positive = [unpair(result[k]['minimum_margin']) for k in reachable
        if result[k]['current_action_strictly_unique']]
    required = [unpair(result[k]['minimum_margin']) for k in reachable
        if result[k]['minimum_margin'] is not None]
    smallest_strict = counts.minimum(positive)
    smallest_required = counts.minimum(required)
    all_closed = all(result[k]['policy_proved_optimal'] for k in reachable)
    C.need(result['root']['policy_proved_optimal'] == all_closed,
        'Root induction includes every actual selected successor branch')
    return {'endpoint': row['endpoint'], 'row': row['row'], 'W_sha256': row['W_sha256'],
        'policy_kind': kind, 'nodes': result, 'policy': dict(fixed['policy']),
        'root_policy_value_interval': fixed['root'],
        'root_node_policy_value_interval': fixed['nodes']['root']['value'],
        'root_common_fee_subtracted_once': pair(row['fees']['root']),
        'root_policy_proved_optimal': result['root']['policy_proved_optimal'],
        'root_action_strictly_unique': result['root']['current_action_strictly_unique'],
        'selected_reachable_keys': reachable,
        'all_selected_reachable_node_policies_proved_optimal': all_closed,
        'unclosed_reachable_nodes': [k for k in reachable if not result[k]['policy_proved_optimal']],
        'minimum_strict_margin': None if smallest_strict is None else pair(smallest_strict),
        'minimum_required_margin': None if smallest_required is None else pair(smallest_required),
        'minimum_strict_margin_scope': 'only_reachable_nodes_proved_strict_with_competitors',
        'only_stop_margin_is_null': True, 'full_policy_uniqueness_claimed': False,
        'hard_codec_IEEE_or_primitive_VJP_derivative_qualification_claimed': False}


def construct(graphs, reports, arithmetic):
    before = len(arithmetic.points)
    operations_before = arithmetic.operations
    counts = Counts(arithmetic.check)
    names = [g['endpoint'] for g in graphs]
    C.need(names == [r['endpoint'] for r in reports], 'Same complete admitted endpoints')
    output = {}
    for graph, report in zip(graphs, reports):
        C.need([r['row'] for r in graph['rows']] == [0, 1] and len(report['rows']) == 2,
            'Both actual rows for policy status')
        output[graph['endpoint']] = []
        for row, answer in zip(graph['rows'], report['rows']):
            output[graph['endpoint']].append({kind: one(row, answer[kind], answer['optimal'],
                kind, arithmetic, counts) for kind in KINDS})
    C.need(len(arithmetic.points) == before
        and arithmetic.operations - operations_before == counts.counts['margin_differences'],
        'Only exact saved margin subtractions; no new risk enclosure')
    return {'schema': C.PROFILE + '.selected-policy-optimality',
        'completed_endpoints': names, 'endpoint_rows': output,
        'counts': counts.counts, 'hard_caps': dict(counts.LIMITS),
        'new_risk_points': 0, 'counted_arithmetic_subtractions': arithmetic.operations - operations_before,
        'induction_uses_complete_other_action_optimal_uppers': True,
        'unknown_does_not_assert_suboptimality': True,
        'original_owner_or_acceptance_changed': False,
        'new_actor_or_gradient_qualification': False}
