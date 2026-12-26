"""Independent finite fee calculations and fixed greedy-tree synthetic examples."""
from decimal import Decimal, localcontext
import math
import numpy as np
from fee_fit import fit, midpoint, empirical_objective
from fee_tree import ETA, PRICE, Node, Tree, choose


def examples():
    z = np.zeros((32, 15), dtype=np.float64)
    z[16:, :2] = 1.
    records = []
    for kind in ('risk', 'mean_loss'):
        base = .5 if kind == 'risk' else -.5
        for name, difference, split in [('weak', .0005, False), ('strong', .01, True)]:
            target = np.full((32, 7), .9 if kind == 'risk' else -.2)
            target[:, :2] = base+difference
            target[:16, 0], target[16:, 1] = base, base
            tree, stats, ledger = fit(z, target, kind)
            with localcontext() as context:
                context.prec = 70
                sums = [sum(Decimal.from_float(float(v)) for v in target[:, j]) for j in range(7)]
                left = min(sum(Decimal.from_float(float(v)) for v in target[:16, j]) for j in range(7))
                right = min(sum(Decimal.from_float(float(v)) for v in target[16:, j]) for j in range(7))
                fee = Decimal.from_float(PRICE)
                charged = ((Decimal.from_float(ETA)*fee).exp()*(left+right) if kind == 'risk'
                           else left+right+fee*32)
                expected_gain = (min(sums)-charged)/32
            if (bool(stats['split_count']) != split or (expected_gain > Decimal('1e-12')) != split
                    or ledger.shape != (2, 11)
                    or max(abs(float(expected_gain)-row[-1]) for row in ledger) > 2e-15):
                raise AssertionError('Independent fee calculation or exhaustive legal enumeration differs')
            if split:
                if (tree.nodes[0].feature != 0 or tree.nodes[0].threshold != .5
                        or not np.array_equal(choose(tree, z)['route_indices'], np.repeat([0, 1], 16))):
                    raise AssertionError('Feature/threshold/route tie order or split routes differ')
            elif tree.nodes[0].route != 0:
                raise AssertionError('Equal leaf scores did not choose the lower route index')
            if not split and not min(sums) > left+right:
                raise AssertionError('The fee-blind counterexample lacks a positive gross improvement')
            records.append({'kind': kind, 'case': name, 'split': split,
                            'independent_mean_gain': float(expected_gain),
                            'implemented_mean_gain': float(ledger[0, -1]),
                            'baseline': stats['baseline_mean_objective'], 'final': stats['final_mean_objective']})
    narrow = np.full((32, 7), .9)
    bad = math.exp(ETA*PRICE)-.5+1e-13
    narrow[:, :2] = bad
    narrow[:16, 0], narrow[16:, 1] = .5, .5
    _, near_stats, near_ledger = fit(z, narrow, 'risk')
    if near_stats['split_count'] or not 0 < near_ledger[0, -1] < 1e-12:
        raise AssertionError('The strict mean-improvement margin was not applied')
    adjacent = z.copy()
    adjacent[:16, :2], adjacent[16:, :2] = 1., np.nextafter(1., 2.)
    _, adjacent_stats, adjacent_ledger = fit(adjacent, narrow, 'risk')
    if len(adjacent_ledger) or adjacent_stats['unrepresentable_midpoints'] != 2:
        raise AssertionError('An unrepresentable strict midpoint was admitted')
    maximum = float(np.finfo(np.float64).max)
    if midpoint(-maximum, maximum) != 0. or midpoint(1., np.nextafter(1., 2.)) is not None:
        raise AssertionError('Midpoint overflow or strict separation rule differs')
    return {'fee_examples': records, 'near_positive_but_rejected_mean_gain': float(near_ledger[0, -1]),
            'unrepresentable_midpoints_rejected': 2, 'constant_columns_have_no_candidates': True}


def depth_accounting():
    tree = Tree('risk', (Node(0, .5, 1, 2, -1, 48), Node(-1, 0., -1, -1, 0, 16),
                        Node(1, .5, 3, 4, -1, 32), Node(-1, 0., -1, -1, 0, 16),
                        Node(-1, 0., -1, -1, 1, 16)), 48)
    z = np.zeros((48, 15))
    z[16:, 0], z[32:, 1] = 1., 1.
    target = np.full((48, 7), .5)
    selected = choose(tree, z)
    value = empirical_objective(tree, z, target)
    actual = -math.log(value)/ETA
    external_mean_fee = -math.log(.5)/ETA-PRICE*float(selected['tree_depth'].mean())
    if abs(actual-external_mean_fee) <= 1e-9 or not np.array_equal(selected['tree_depth'], np.repeat([1, 2, 2], 16)):
        raise AssertionError('Variable test fees were replaced by an external average fee')
    return {'actual_root_ce': actual, 'incorrect_external_mean_fee_ce': external_mean_fee,
            'difference': actual-external_mean_fee, 'tree_tests': int(selected['tree_depth'].sum())}
