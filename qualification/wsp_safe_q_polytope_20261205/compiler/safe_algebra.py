"""Exact policy-improvement and affine-comparison algebra; no data I/O or solve."""
from fractions import Fraction as Q
import math

Q_ACTIONS = (1, 2, 3)
TERMINALS = (0, 4, 5)
DELTA = Q(1, 2**20)
EPSILON = Q(1, 2**35)
DIMENSION = 147


def legal_argmax(scores, legal):
    assert len(scores) == len(legal) == 6
    assert all(isinstance(x, bool) for x in legal) and any(legal)
    return max((a for a in range(6) if legal[a]), key=lambda a: (scores[a], -a))


def exact_affine(hidden, theta):
    assert len(hidden) == 48 and all(abs(h) <= 1 for h in hidden)
    assert len(theta) == 3 and all(len(row) == 49 for row in theta)
    x = tuple(hidden) + (Q(1),)
    return tuple(sum(w*h for w, h in zip(row, x)) for row in theta)


def terminal_difference(endpoint, before, after):
    assert before in TERMINALS and after in TERMINALS
    low, high = endpoint
    assert 0 <= low <= high <= 1
    signs = {0: 0, 4: -1, 5: 1}
    coefficient = signs[after] - signs[before]
    values = (coefficient*(2*low-1), coefficient*(2*high-1))
    return min(values), max(values)


def advantage_bounds(node, q_values, baseline_value):
    baseline = node['baseline']
    assert node['legal'][baseline] and baseline in q_values
    assert q_values[baseline] == baseline_value
    result = {}
    for action, band in q_values.items():
        assert node['legal'][action] and band[0] <= band[1]
        if action == baseline:
            result[action] = (Q(0), Q(0))
        elif action in TERMINALS and baseline in TERMINALS:
            result[action] = terminal_difference(node['endpoint'], baseline, action)
        else:
            result[action] = (band[0]-baseline_value[1], band[1]-baseline_value[0])
    assert set(result) == {a for a in range(6) if node['legal'][a]}
    return result


def safe_actions(node, advantages):
    assert advantages[node['baseline']] == (0, 0)
    result = tuple(a for a in range(6) if node['legal'][a] and advantages[a][0] >= 0)
    assert node['baseline'] in result
    return result


def fixed_dominates(scores, winner, opponent):
    assert winner in TERMINALS and opponent in TERMINALS and winner != opponent
    return (scores[winner], -winner) > (scores[opponent], -opponent)


def score(action, affine, observed_scores):
    return affine[action-1] if action in Q_ACTIONS else observed_scores[action]


def comparison(hidden, affine_old, observed_scores, winner, opponent, margin):
    """Return A,b for A Delta <= b, or None for a proven fixed comparison."""
    assert winner != opponent and 0 <= winner < 6 and 0 <= opponent < 6
    assert margin > 0 and len(hidden) == 48 and all(abs(h) <= 1 for h in hidden)
    if winner in TERMINALS and opponent in TERMINALS:
        if not fixed_dominates(observed_scores, winner, opponent):
            raise ValueError('immutable native order does not select requested winner')
        return None
    x = tuple(hidden) + (Q(1),)
    coefficients = {}
    if opponent in Q_ACTIONS:
        coefficients.update({49*(opponent-1)+j: h for j, h in enumerate(x) if h})
    if winner in Q_ACTIONS:
        coefficients.update({49*(winner-1)+j: -h for j, h in enumerate(x) if h})
    count = int(winner in Q_ACTIONS) + int(opponent in Q_ACTIONS)
    rhs = score(winner, affine_old, observed_scores)-score(opponent, affine_old, observed_scores)-margin-count*EPSILON
    return coefficients, rhs


def float_down(value):
    result = float(value)
    assert math.isfinite(result)
    if Q.from_float(result) > value:
        result = math.nextafter(result, -math.inf)
    assert Q.from_float(result) <= value
    return result


def safe_policy_improvement_bound(nodes, selected, original_values, action_values, propagate):
    """Exact outer bands and independently inductive lower certificates.

    The callback algebra is supplied by the independently qualified graph
    implementation. This function neither runs a model nor chooses a policy.
    """
    assert len(nodes) == len(selected) == len(original_values)
    n = len(nodes)
    values = [None]*n
    improvement_lower = [None]*n
    for i in sorted(range(n), key=lambda j: (nodes[j]['state']['tick'], j), reverse=True):
        node = nodes[i]
        q_original = action_values(node, original_values)
        advantages = advantage_bounds(node, q_original, original_values[i])
        assert selected[i] in safe_actions(node, advantages)
        values[i] = action_values(node, values)[selected[i]]
        lower = advantages[selected[i]][0]
        if selected[i] in Q_ACTIONS:
            descendants = [(v, v) if v is not None else None for v in improvement_lower]
            lower += propagate(node['edges'][selected[i]], descendants, False)[0]
        assert lower >= 0
        improvement_lower[i] = lower
    return values, improvement_lower
