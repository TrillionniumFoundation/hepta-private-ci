"""Exact attribution of saved decision/value words; no recursive policy solve."""
from fractions import Fraction as F
import math

TERMINAL = (0, 4, 5)
ACTION_NAMES = ('STOP', 'WAIT', 'READ', 'REPAIR', 'SUBMIT0', 'SUBMIT1')


def rational(value):
    if type(value) is F:
        return value
    if type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)):
        raise ValueError('finite scalar number required')
    return F(value)


def pair(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


def decompose(graph, old_actions, new_actions, old_values, new_values, occupancy,
              observed_difference, work, budget=lambda: None, *, progress=None):
    """Three local contractions and one flow residual, with all inputs immutable."""
    if progress is None:
        progress = {}
    progress.update(stage='VALIDATING_SAVED_INPUTS', rows_completed=0)
    n = len(graph['states'])
    if not 0 < n <= 20000 or any(len(v) != n for v in
            (old_actions, new_actions, old_values, new_values, occupancy,
             graph['masks'], graph['terminal'], graph['edges'])):
        raise ValueError('complete fixed dimensions')
    initial = graph['initial']
    if type(initial) is not int or not 0 <= initial < n:
        raise ValueError('initial state index')
    old = tuple(map(rational, old_values))
    new = tuple(map(rational, new_values))
    d = tuple(map(rational, occupancy))
    if min(d) < 0:
        raise ValueError('nonnegative saved occupancy')
    x = tuple(b - a for a, b in zip(old, new))
    progress['saved_initial_value_difference'] = x[initial]
    edges = []
    terminal = []
    for i in range(n):
        if i % 64 == 0:
            budget()
        mask = graph['masks'][i]
        if len(mask) != 6 or any(type(v) is not bool for v in mask):
            raise ValueError('six legal mask bits')
        for a in (old_actions[i], new_actions[i]):
            if type(a) is not int or not 0 <= a < 6 or not mask[a]:
                raise ValueError('legal saved action')
        if len(graph['terminal'][i]) != 6 or len(graph['edges'][i]) != 3:
            raise ValueError('fixed action layout')
        terminal.append(tuple(map(rational, graph['terminal'][i])))
        cooked = []
        for outgoing in graph['edges'][i]:
            converted = []
            for probability, after, fee in outgoing:
                if type(after) is not int or not 0 <= after < n:
                    raise ValueError('edge destination')
                probability, fee = rational(probability), rational(fee)
                if probability < 0 or fee < 0:
                    raise ValueError('nonnegative stored weight and fee')
                converted.append((probability, after, fee))
            cooked.append(tuple(converted))
        edges.append(tuple(cooked))

    def q(i, action, values):
        work['local_action_contractions'] = work.get('local_action_contractions', 0) + 1
        if action in TERMINAL:
            return terminal[i][action]
        value = F(0)
        for probability, after, fee in edges[i][action - 1]:
            value += probability * (values[after] - fee)
            work['local_value_edge_products'] = work.get('local_value_edge_products', 0) + 1
        return value

    # Every RHS reads the original d tuple. This is P_E^T d, not an occupancy DP.
    flow = list(d)
    progress.update(stage='FLOW_CONTRACTION', flow_residual_prefix=flow, flow_rows_completed=0)
    flow[initial] -= 1
    for i, action in enumerate(new_actions):
        if action not in TERMINAL:
            for probability, after, _ in edges[i][action - 1]:
                flow[after] -= d[i] * probability
                work['flow_edge_products'] = work.get('flow_edge_products', 0) + 1
        progress['flow_rows_completed'] = i + 1

    rows = []
    progress.update(stage='LOCAL_ACTION_CONTRACTIONS', rows=rows)
    action_sum = F(0)
    bellman_sum = F(0)
    flow_sum = F(0)
    for i in range(n):
        if i % 64 == 0:
            budget()
        q_old = q(i, old_actions[i], old)
        q_new_reference = q(i, new_actions[i], old)
        q_new_value = q(i, new_actions[i], new)
        contrast = q_new_reference - q_old
        old_residual = q_old - old[i]
        new_residual = q_new_value - new[i]
        action = d[i] * contrast
        bellman = d[i] * (old_residual - new_residual)
        correction = -flow[i] * x[i]
        action_sum += action
        bellman_sum += bellman
        flow_sum += correction
        rows.append({'node': i, 'old_action': old_actions[i], 'new_action': new_actions[i],
            'occupancy': d[i], 'local_action_contrast': contrast,
            'action_contribution': action, 'old_bellman_residual': old_residual,
            'new_bellman_residual': new_residual, 'bellman_correction': bellman,
            'flow_residual': flow[i], 'flow_correction': correction,
            'saved_value_difference': x[i]})
        progress.update(rows_completed=i + 1, action_sum=action_sum,
                        bellman_correction=bellman_sum, flow_correction=flow_sum)
    observed = rational(observed_difference)
    subtraction_correction = observed - x[initial]
    total = action_sum + bellman_sum + flow_sum + subtraction_correction
    if total != observed:
        raise ArithmeticError('exact saved-word telescoping identity')
    progress.update(stage='COMPLETE', observed_difference=observed,
                    subtraction_correction=subtraction_correction, exact_identity_residual=total - observed)
    work['exact_saved_word_identities'] = work.get('exact_saved_word_identities', 0) + 1
    return {'rows': rows, 'action_sum': action_sum, 'bellman_correction': bellman_sum,
        'flow_correction': flow_sum, 'subtraction_correction': subtraction_correction,
        'observed_difference': observed, 'exact_identity_residual': total - observed,
        'saved_initial_value_difference': x[initial],
        'negative_action_sum': sum((r['action_contribution'] for r in rows if r['action_contribution'] < 0), F(0)),
        'positive_action_sum': sum((r['action_contribution'] for r in rows if r['action_contribution'] > 0), F(0)),
        'maximum_absolute_flow_residual': max(map(abs, flow)),
        'new_recursive_policy_or_occupancy_passes': 0}


def margin_contributions(old_head, new_head, hidden, old_scores, new_scores,
                         old_action, new_action, work):
    """49 exact delta-head products; recorded score rounding is a separate term."""
    if (len(old_head) != 4 or len(new_head) != 4 or len(hidden) != 49
            or any(len(row) != 49 for row in old_head + new_head)
            or len(old_scores) != 6 or len(new_scores) != 6
            or old_action == new_action):
        raise ValueError('one changed action, full fixed head and hidden row')
    if old_head[3] != new_head[3]:
        raise ValueError('protected Belief head')
    for a in TERMINAL:
        if old_scores[a] != new_scores[a]:
            raise ValueError('protected terminal score words')

    def delta(a, j):
        return F(0) if a in TERMINAL else rational(new_head[a - 1][j]) - rational(old_head[a - 1][j])

    terms = []
    for j in range(49):
        terms.append((delta(new_action, j) - delta(old_action, j)) * rational(hidden[j]))
        work['delta_margin_coordinate_products'] = work.get('delta_margin_coordinate_products', 0) + 1
    old_margin = rational(old_scores[new_action]) - rational(old_scores[old_action])
    new_margin = rational(new_scores[new_action]) - rational(new_scores[old_action])
    if old_margin > 0 or new_margin < 0:
        raise ValueError('saved actions must dominate their pairwise rival')
    change = new_margin - old_margin
    exact_sum = sum(terms, F(0))
    rounding = change - exact_sum
    if exact_sum + rounding != change:
        raise ArithmeticError('delta-margin identity')
    work['exact_margin_identities'] = work.get('exact_margin_identities', 0) + 1
    return {'old_margin': old_margin, 'new_margin': new_margin,
        'actual_margin_change': change, 'exact_coordinate_sum': exact_sum,
        'recorded_floating_residual': rounding,
        'terms': [{'coordinate': j, 'contribution': v} for j, v in enumerate(terms)],
        'ranking': sorted(range(49), key=lambda j: (-abs(terms[j]), j)),
        'single_coordinate_intervention_performed': False}
