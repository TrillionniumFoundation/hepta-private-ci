"""Exact finite-model truth; no CE enclosure or graph function is called."""
from fractions import Fraction as F


def stop_truth(node, actual_fee=None):
    fee = node['common_fee_estimate'] if actual_fee is None else actual_fee
    payoff, mass_log = node['values'][0], node['log_masses'][0]
    return {'normalized': payoff - fee, 'raw': payoff - fee - mass_log / 4,
            'offset': mass_log / 4, 'true_common_fee': fee}


def finite_truth(case, graphs, extra):
    if case == 'Q01':
        truth = stop_truth(graphs['Q01.normalized']['nodes'][0])
        return {**truth, 'optimal': truth['normalized'],
                'normalized_difference': F(), 'raw_difference': truth['offset']}
    if case == 'Q02':
        terminal, parent = graphs['Q02.opportunity']['nodes']
        continuation, stop, fee = terminal['anchor'], parent['values'][0], parent['common_fee_estimate']
        return {'optimal': max(stop, continuation) - fee, 'policy': stop - fee,
                'difference': max(stop, continuation) - stop, 'continuation_truth': continuation}
    if case == 'Q03':
        first, second, parent = graphs['Q03.raw']['nodes']
        a, b = stop_truth(first), stop_truth(second)
        def transition(x, y):
            return (x*x + y*y) / 4
        normal = transition(a['normalized'], b['normalized'])
        raw = transition(a['raw'], b['raw'])
        box = extra['Q03_domain']
        return {'normalized_children': (a['normalized'], b['normalized']),
            'raw_children': (a['raw'], b['raw']), 'sum_child_offsets': a['offset'] + b['offset'],
            'normal_parent': normal, 'raw_parent': raw, 'difference': normal - raw,
            'zero_average_shift_prediction': normal,
            'finite_transition': 'T(x,y)=(x*x+y*y)/4; not the physical cubic C0',
            'domain': box, 'L_sup_norm': F(1, 2), 'local_error': F(),
            'derivative_row_sum_bound': (box[1] + box[1]) / 2,
            'parent_anchor_operator_value': transition(first['anchor'], second['anchor'])}
    if case == 'Q05':
        child, parent = graphs['Q05.future_fee_uncertain']['nodes']
        actual_fee = extra['Q05_actual_common_fee']
        child_value = stop_truth(child, actual_fee)['normalized']
        terminal, opportunity, context = graphs['Q05.current_fee_context']['nodes']
        optimal = max(opportunity['values'][0], terminal['anchor']) - actual_fee
        policy = opportunity['values'][0] - actual_fee
        return {'true_common_fee': actual_fee,
            'true_fee_deviation': abs(actual_fee - child['common_fee_estimate']),
            'future_fee_child': child_value, 'future_fee_parent': child_value / 2,
            'future_fee_parent_difference': F(), 'opportunity_optimal': optimal,
            'opportunity_policy': policy, 'opportunity_difference': optimal - policy,
            'equal_context_optimal': optimal, 'equal_context_policy': policy}
    raise ValueError('Undeclared finite oracle case')
