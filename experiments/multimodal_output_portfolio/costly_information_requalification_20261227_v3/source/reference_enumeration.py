"""Independent finite policy-tree expansion, authored for requalification V3.

This reference does not call the Bellman recursion or its branch/posterior
routine. It expands the hidden state and every signal history directly.
The shared certified transcendental arithmetic is used only after this exact
reference has returned its pathwise exponential polynomial.
"""
from fractions import Fraction as F
from functools import lru_cache

ENTRY = F(1, 2000)
CRITIC = F(1, 2000)
BIT = F(1, 2000)
EMIT = F(1297036692682703, 288230376151711744)
QUERY = F(1297036692682703, 144115188075855872)
TERMINALS = (0, 1, 8, 9)
THETA_LOSSES = {
    0: (F(1), F(1)), 1: (F(1, 4), F(1)),
    8: (F(1), F(1, 4)), 9: (F(3, 8), F(3, 8)),
}


@lru_cache(maxsize=3)
def trees(depth):
    if type(depth) is not int or not 0 <= depth <= 2:
        raise ValueError('Reference horizon is fixed at zero, one or two')
    out = [('emit', m) for m in TERMINALS]
    if depth:
        children = trees(depth - 1)
        out.extend(('query', a, b) for a in children for b in children)
    return tuple(out)


def paths(policy, prior, accuracy):
    if type(prior) is not F or type(accuracy) is not F:
        raise TypeError('Exact rational reference inputs')
    if not 0 <= prior <= 1 or not 0 < accuracy < 1:
        raise ValueError('Reference prior and accuracy')
    result = []

    def visit(node, theta, probability, cash, work, history):
        cash += CRITIC
        work += 1
        if node[0] == 'emit':
            mask = node[1]
            if mask not in TERMINALS or len(node) != 2:
                raise ValueError('Reference terminal syntax')
            count = mask.bit_count()
            result.append({
                'theta': theta, 'history': history, 'mask': mask,
                'joint_probability': probability,
                'cash': cash + EMIT + count * BIT,
                'resource': work + count,
                'terminal_exponential_loss': THETA_LOSSES[mask][theta],
            })
        elif node[0] == 'query' and len(node) == 3:
            for signal in (0, 1):
                signal_probability = accuracy if signal == theta else 1 - accuracy
                visit(node[1 + signal], theta, probability * signal_probability,
                      cash + QUERY, work + 18, history + (signal,))
        else:
            raise ValueError('Reference finite policy syntax')

    for theta, probability in ((0, 1 - prior), (1, prior)):
        visit(policy, theta, probability, ENTRY, 1, ())
    if sum(p['joint_probability'] for p in result) != 1:
        raise AssertionError('The independently expanded physical law is normalized')
    return tuple(result)


def score_tree(policy, prior, accuracy, budget):
    expanded = paths(policy, prior, accuracy)
    coefficients = {}
    for row in expanded:
        c = row['cash']
        coefficients[c] = coefficients.get(c, F()) + (
            row['joint_probability'] * row['terminal_exponential_loss'])
    polynomial = tuple(sorted((k, v) for k, v in coefficients.items() if v))
    maximum = max(row['resource'] for row in expanded)
    return {
        'policy': policy, 'paths': expanded, 'moment_polynomial': polynomial,
        'max_path_resource': maximum, 'admissible': maximum <= budget,
        'path_count': len(expanded),
    }


def all_trees(prior, accuracy, depth, budget):
    return tuple(score_tree(t, prior, accuracy, budget) for t in trees(depth))


def irrelevant_bits_dominance():
    """All sixteen masks are accounted for before the four-mask reduction."""
    rows = []
    for mask in range(16):
        effective = mask & 9
        lost = mask.bit_count() - effective.bit_count()
        rows.append({
            'mask': mask, 'effective_mask': effective,
            'loss_theta0': THETA_LOSSES[effective][0],
            'loss_theta1': THETA_LOSSES[effective][1],
            'additional_resource': lost, 'additional_cash': lost * BIT,
            'same_terminal_loss_for_every_theta': True,
        })
    return tuple(rows)
