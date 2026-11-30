"""Conditional monotone bounds for the original ordered binary64 policy DP."""
from fractions import Fraction
import copy
import math
import struct
import exact_dag_certificate as exact

TERMINAL = (0, 4, 5)


def charge(work, key, amount=1):
    work[key] = work.get(key, 0) + amount


def _word(value):
    return struct.pack('<d', float(value))


def action_value(graph, node, action, values, work, budget):
    """Same p != 0 branch, subtraction, multiplication and left fold as vg.evaluate."""
    charge(work, 'ordered_action_values_attempted'); budget()
    if action in TERMINAL:
        value = float(graph['terminal'][node][action])
    else:
        value = 0.0
        for probability, after, fee in graph['edges'][node][action - 1]:
            if probability:
                charge(work, 'ordered_edges_attempted'); budget()
                difference = float(values[after]) - fee
                product = probability * difference
                value += product
                charge(work, 'ordered_subtractions_completed')
                charge(work, 'ordered_products_completed')
                charge(work, 'ordered_additions_completed')
                charge(work, 'ordered_edges_completed')
                if not all(map(math.isfinite, (difference, product, value))):
                    raise ArithmeticError('finite ordered intermediate required')
            else:
                charge(work, 'zero_edges_skipped')
    if not math.isfinite(value):
        raise ArithmeticError('finite terminal/ordered result required')
    charge(work, 'ordered_action_values_completed')
    return value


def prepare(graph, actions, stored_values, work, budget):
    """Validate the DAG and replay all baseline value words before deriving safe sets."""
    graph = copy.deepcopy(graph)
    scalars = [x for row in graph['terminal'] for x in row]
    scalars += [x for row in graph['edges'] for outgoing in row for p, _, fee in outgoing for x in (p, fee)]
    if any(type(x) is not float or not math.isfinite(x) for x in scalars):
        raise ValueError('original graph numeric entries must be finite binary64 words')
    charge(work, 'exact_graph_validations_attempted'); budget()
    checked = exact.validate(graph, actions, actions)
    charge(work, 'exact_graph_validations_completed')
    n, order, initial, masks, terminal, edges, _, _ = checked
    if len(stored_values) != n or not all(math.isfinite(float(v)) for v in stored_values):
        raise ValueError('complete finite baseline value words')
    actual = [0.0] * n
    mathematical = [Fraction()] * n
    mathematical_q = [row.copy() for row in terminal]
    float_q = [[None] * 6 for _ in range(n)]
    for node in reversed(order):
        charge(work, 'incumbent_value_nodes_attempted'); budget()
        for action, legal in enumerate(masks[node]):
            if not legal:
                continue
            float_q[node][action] = action_value(graph, node, action, actual, work, budget)
            if action not in TERMINAL:
                mathematical_q[node][action] = sum((p * (mathematical[after] - fee)
                    for p, after, fee in edges[node][action - 1]), Fraction())
                charge(work, 'exact_incumbent_edges_completed', len(edges[node][action - 1]))
        actual[node] = float_q[node][actions[node]]
        mathematical[node] = mathematical_q[node][actions[node]]
        if _word(actual[node]) != _word(stored_values[node]):
            raise ValueError('stored incumbent value word differs from original ordered replay')
        charge(work, 'incumbent_value_nodes_completed')
    safe = [[bool(legal and float_q[s][a] >= actual[s]
                  and mathematical_q[s][a] >= mathematical[s]) for a, legal in enumerate(row)]
            for s, row in enumerate(masks)]
    if any(not row[actions[s]] for s, row in enumerate(safe)):
        raise ArithmeticError('incumbent must belong to both safety sets')
    charge(work, 'incumbent_ordered_DPs_completed')
    charge(work, 'incumbent_exact_DPs_completed')
    return dict(graph=graph, initial=initial, old_actions=list(actions), values=actual, exact_values=mathematical,
        exact_q=mathematical_q, ordered_q=float_q, safe=safe,
        source_authenticated=False, numeric_premises_attested=False)


def upper(prepared, allowed, work, budget):
    """Relaxed maximum original ordered value; not a shared-head feasibility claim."""
    graph = prepared['graph']
    n = len(graph['states'])
    if len(allowed) != n:
        raise ValueError('complete allowed-action rows')
    values, actions = [0.0] * n, [0] * n
    for node in reversed(graph['order']):
        row = allowed[node]
        if (len(row) != 6 or any(type(x) is not bool for x in row)
                or any(x and not graph['masks'][node][a] for a, x in enumerate(row)) or not any(row)):
            raise ValueError('nonempty subset of legal actions required')
        candidates = [(action_value(graph, node, a, values, work, budget), a)
                      for a, legal in enumerate(row) if legal]
        value, action = max(candidates, key=lambda item: (item[0], -item[1]))
        values[node], actions[node] = value, action
        charge(work, 'relaxed_ordered_value_nodes_completed')
    charge(work, 'relaxed_ordered_DPs_completed')
    return dict(values=values, actions=actions, initial_value=values[graph['initial']],
                source_authenticated=False, shared_head_feasibility=False)


def mean_words(values):
    if not values or not all(math.isfinite(float(v)) for v in values):
        raise ValueError('nonempty finite observed F64 values')
    return sum((Fraction(float(v)) for v in values), Fraction()) / len(values)
