"""Exhaustive local splits with direct compensated finite sums and explicit fees."""
import math
import numpy as np
from fee_tree import (ETA, PRICE, MAX_DEPTH, MIN_LEAF, KINDS, STATIC_WORK,
                      Node, Tree, choose, features, validate)

MIN_MEAN_GAIN = 1e-12
COLUMNS = ('node', 'feature', 'threshold', 'left_count', 'right_count',
           'left_route', 'right_route', 'left_sum', 'right_sum', 'charged_sum', 'mean_gain')


def midpoint(lower, upper):
    if not math.isfinite(lower) or not math.isfinite(upper) or not lower < upper:
        return None
    value = (lower+upper)/2 if lower <= 0 <= upper else lower+(upper-lower)/2
    return value if math.isfinite(value) and lower < value < upper else None


def admitted_targets(value, count, kind):
    target = np.asarray(value)
    if (kind not in KINDS or target.dtype != np.float64 or target.shape != (count, 7)
            or not np.isfinite(target).all()):
        raise ValueError('Invalid complete static-route fit targets')
    cost = PRICE*STATIC_WORK
    lower, upper = ((np.exp(-ETA*(1-cost)), np.exp(ETA*cost)) if kind == 'risk' else (cost-1, cost))
    if np.any(target < lower-2e-14) or np.any(target > upper+2e-14):
        raise ValueError('Static targets exceed the fixed physical reward bounds')
    return target


def route_sums(target, rows):
    values = tuple(math.fsum(float(target[row, route]) for row in rows) for route in range(7))
    index = min(range(7), key=lambda j: (values[j], j))
    return values, index


def split_cost(left, right, count, kind):
    subtotal = math.fsum((left, right))
    return math.exp(ETA*PRICE)*subtotal if kind == 'risk' else math.fsum((subtotal, PRICE*count))


def empirical_objective(tree, z, target):
    selected = choose(tree, z)
    atoms = [float(target[i, route])*math.exp(ETA*PRICE*int(depth)) if tree.kind == 'risk'
             else math.fsum((float(target[i, route]), PRICE*int(depth)))
             for i, (route, depth) in enumerate(zip(selected['route_indices'], selected['tree_depth']))]
    return math.fsum(atoms)/len(z)


def fit(value, targets, kind):
    z = features(value)
    target = admitted_targets(targets, len(z), kind)
    if len(z) < MIN_LEAF:
        raise ValueError('Insufficient fit rows for the frozen leaf contract')
    nodes, records, candidates = [], [], []
    omitted_midpoints = 0

    def grow(rows, depth):
        nonlocal omitted_midpoints
        index = len(nodes)
        sums, leaf_route = route_sums(target, rows)
        baseline = sums[leaf_route]
        nodes.append(Node(-1, 0., -1, -1, leaf_route, len(rows)))
        record = {'node': index, 'depth': depth, 'fit_rows': len(rows),
                  'route_sums': list(sums), 'leaf_route': leaf_route,
                  'baseline_sum': baseline, 'candidate_start': len(candidates), 'split': None}
        records.append(record)
        best = None
        if depth < MAX_DEPTH and len(rows) >= 2*MIN_LEAF:
            for feature in range(z.shape[1]):
                ordered = rows[np.argsort(z[rows, feature], kind='stable')]
                for cut in range(MIN_LEAF, len(rows)-MIN_LEAF+1):
                    lower, upper = (float(z[ordered[pos], feature]) for pos in (cut-1, cut))
                    if not lower < upper:
                        continue
                    threshold = midpoint(lower, upper)
                    if threshold is None:
                        omitted_midpoints += 1
                        continue
                    # Direct fsum for every legal candidate; no prefix difference can admit a split.
                    left = rows[z[rows, feature] <= threshold]
                    right = rows[z[rows, feature] > threshold]
                    if len(left) != cut or min(len(left), len(right)) < MIN_LEAF:
                        raise AssertionError('Midpoint failed to separate its declared fit rows')
                    left_sums, lr = route_sums(target, left)
                    right_sums, rr = route_sums(target, right)
                    charged = split_cost(left_sums[lr], right_sums[rr], len(rows), kind)
                    gain = (baseline-charged)/len(rows)
                    candidate = (index, feature, threshold, len(left), len(right), lr, rr,
                                 left_sums[lr], right_sums[rr], charged, gain)
                    candidates.append(candidate)
                    if charged < baseline and gain > MIN_MEAN_GAIN:
                        key = (-gain, feature, threshold, lr, rr)
                        if best is None or key < best[0]:
                            best = key, candidate, left, right
        record['candidate_stop'] = len(candidates)
        if best is not None:
            _, selected, left, right = best
            li, ri = grow(left, depth+1), grow(right, depth+1)
            nodes[index] = Node(selected[1], selected[2], li, ri, -1, len(rows))
            record['split'] = {name: value for name, value in zip(COLUMNS, selected)}
        return index

    rows = np.arange(len(z), dtype=np.int64)
    baseline_sums, baseline_route = route_sums(target, rows)
    grow(rows, 0)
    result = Tree(kind, tuple(nodes), len(z))
    validate(result)
    baseline = baseline_sums[baseline_route]/len(z)
    objective = empirical_objective(result, z, target)
    split_count = sum(node.feature >= 0 for node in result.nodes)
    if (split_count and not objective < baseline) or objective > baseline:
        raise FloatingPointError('Accepted local splits did not reduce the full charged fit objective')
    stats = {'kind': kind, 'fit_rows': len(z), 'max_depth': MAX_DEPTH, 'min_leaf': MIN_LEAF,
             'minimum_mean_gain': MIN_MEAN_GAIN, 'split_count': split_count,
             'baseline_route': baseline_route, 'baseline_mean_objective': baseline,
             'final_mean_objective': objective, 'node_count': len(nodes),
             'legal_candidates': len(candidates), 'unrepresentable_midpoints': omitted_midpoints,
             'all_candidate_sums': 'math.fsum directly from each child row set',
             'candidate_columns': list(COLUMNS), 'nodes': records,
             'hyperparameter_search': False, 'population_improvement_proven': False}
    table = np.asarray(candidates, dtype=np.float64).reshape((-1, len(COLUMNS)))
    return result, stats, table
