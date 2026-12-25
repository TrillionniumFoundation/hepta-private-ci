"""Predeclared finite synthetic checks; no actual model or world loading."""
from collections import defaultdict
from fractions import Fraction as F
from hull_core import Algebra, Compiler, action_at, partition
from reference import Reference
from pmf import Replay, mix, metrics


def row(index, positive, fee=F(0), edges=None):
    edges = {} if edges is None else edges
    return dict(state=index, tick=index, fee=fee, positive=positive,
                reachable=True, legal=tuple(sorted({0, 4, 5} | set(edges))), edges=edges)


def compare(laws, eta, cost, depth):
    counts = defaultdict(int)
    compiler = Compiler(laws, eta, cost, counts)
    heads = compiler.compile(0, depth)
    reference = Reference(laws, eta, cost, counts)
    trees = reference.trees(0, depth)
    certificates = {action: compiler.algebra.certificate(heads['actions'][action], values)
                    for action, values in trees.items()}
    compiler.algebra.certificate(heads['value'], tuple(
        vector for values in trees.values() for vector in values))
    pieces = partition(compiler.algebra, heads)
    points = {F(0), F(1, 2), F(1)}
    points.update(point['theta'] for point in pieces['points'])
    points.update((part['low'] + part['high']) / 2 for part in pieces['open_intervals'])
    for theta in sorted(points):
        _, scores = action_at(compiler.algebra, heads, theta)
        assert scores == reference.bayes(0, depth, theta)
    replay = Replay(compiler, counts)
    for theta in (F(0), F(1, 2), F(1)):
        first = replay.replay(0, depth, theta, 0)
        second = replay.replay(0, depth, theta, 1)
        distribution = mix(first, second, theta, counts)
        if cost == F(1, 100):
            summary = metrics(distribution, eta, 0, counts)
            _, scores = action_at(compiler.algebra, heads, theta)
            assert summary['fixed_eta_lower_bound'] + eta / 4 == max(scores.values())
    return compiler, heads, counts, certificates


def run():
    line_counts = defaultdict(int)
    algebra = Algebra(line_counts)
    families = [((F(0), F(0)),), ((F(1), F(0)), (F(0), F(1))),
        ((F(1), F(0)), (F(0), F(1)), (F(2, 5), F(2, 5))),
        ((F(0), F(0)), (F(1), F(1)), (F(2), F(2)), (F(2), F(2))),
        tuple((F(a), F(b)) for a in range(-2, 3) for b in range(-2, 3))]
    for family in families:
        algebra.certificate(algebra.upper(family), family)
    # A law sampled once is different from drawing a new law at every step.
    identity = ((F(1), F(0)), (F(0), F(1)))
    swap = ((F(0), F(1)), (F(1), F(0)))
    def matmul(a, b):
        return tuple(tuple(sum((a[i][k] * b[k][j] for k in range(2)), F(0))
                           for j in range(2)) for i in range(2))
    mixed = tuple(tuple((identity[i][j] + swap[i][j]) / 2 for j in range(2)) for i in range(2))
    assert matmul(identity, identity) == matmul(swap, swap) == identity
    assert matmul(mixed, mixed) == mixed and mixed != identity
    left = [row(0, F(1), edges={2: ((F(9, 10), 1), (F(1, 10), 2))}),
            row(1, F(1)), row(2, F(1))]
    right = [row(0, F(0), edges={2: ((F(1, 10), 1), (F(9, 10), 2))}),
             row(1, F(0)), row(2, F(0))]
    compiler, heads, counts, certificates = compare((left, right), F(2), F(1, 100), 1)
    assert heads['value']['cuts'] == (F(0), F(21, 200), F(179, 200), F(1))
    for theta, expected in ((F(0), 4), (F(1, 2), 2), (F(1), 5)):
        action, scores = action_at(compiler.algebra, heads, theta)
        assert action == expected
        if theta == F(1, 2):
            assert scores[action] == F(39, 50)
    results = [{'name': 'law_information_changes_common_action', 'counts': dict(counts),
                'certificates': certificates}]
    left[0] = row(0, F(1), edges={2: ((F(1), 1), (F(0), 2))})
    right[0] = row(0, F(0), edges={2: ((F(0), 1), (F(1), 2))})
    c, h, n, proofs = compare((left, right), F(2), F(1, 100), 1)
    action, values = action_at(c.algebra, h, F(1, 2))
    assert action == 2 and values[action] == F(49, 50)
    assert n['normalized_Bayes_zero_branches'] > 0
    results.append({'name': 'zero_law_weight_branches', 'counts': dict(n), 'certificates': proofs})
    terminal = ([row(0, F(1, 2))], [row(0, F(1, 2))])
    c, h, n, proofs = compare(terminal, F(2), F(0), 0)
    assert action_at(c.algebra, h, F(1, 2))[0] == 0
    results.append({'name': 'strict_action_tie', 'counts': dict(n), 'certificates': proofs})
    fees = ([row(0, F(1, 2), edges={1: ((F(1), 1),)}), row(1, F(1, 2), F(1, 5))],) * 2
    c, h, n, proofs = compare(fees, F(2), F(1, 100), 1)
    assert action_at(c.algebra, h, F(1, 2))[1][1] == -F(11, 50)
    results.append({'name': 'physical_fee_once_in_terminal_and_two_call_costs',
                    'counts': dict(n), 'certificates': proofs})
    return {'passed': True, 'line_families': len(families), 'line_counts': dict(line_counts),
            'fixed_episode_law_counterexample': True, 'fixtures': results,
            'actual_worlds_loaded': 0, 'actual_model_forwards': 0, 'actual_graph_DPs': 0}
