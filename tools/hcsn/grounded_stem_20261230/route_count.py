"""Independent verification of the one-state fields and all 697 shared exclusions."""
import argparse
from itertools import combinations
import json
from pathlib import Path
from math import sqrt

from route_belief import (HERE, TERMS, augment, constraints, dual_bound, inputs, observer,
                          pair_sum, require, rms, sparse, witness)


def count_signal(total):
    """Static model p=3/5, integer count then specified binary64 ratio."""
    n = abs(total)
    require(n <= 64, 'count beyond tested horizon')
    return (1 if total >= 0 else -1) * float(3**n-2**n) / float(3**n+2**n)


def terms_for(mask):
    return [term for j, term in enumerate(TERMS) if mask & (1 << j)]


def make_signals(rows):
    counts = [r['observations'].count('+') - r['observations'].count('-') for r in rows]
    require(all(len(r['observations']) == 64 for r in rows), 'horizon')
    for p in (60, 75, 90):
        for h in (0, 2, 10, 30):
            yield f'p{p}h{h}', [observer(r['observations'], ((p/100, h/100),)) for r in rows]
    yield 'count', [count_signal(k) for k in counts]
    yield 'raw', [k/64 for k in counts]
    yield 'majority', [(k > 0)-(k < 0) for k in counts]
    yield 'clip4', [max(-1., min(1., k/4)) for k in counts]
    yield 'softsign', [k/(abs(k)+1) for k in counts]


def verify_count(root, report):
    require(report['schema'] == 'hepta.r3.count.train.v1', 'schema')
    rows, prior, probes = inputs(root)
    signals = dict(make_signals(rows))
    cons = {k: constraints(rows, k, prior[k], probes[k]) for k in prior}
    require(report['terms'] == ['*'.join('m' if j == 4 else f'u{j}' for j in t) for t in TERMS],
            'term order')

    def problem(rep, key, mask):
        terms = terms_for(mask)
        H = [augment(r['features'][rep], m, terms) for r, m in zip(rows, signals[key])]
        scales = [rms(col) for col in zip(*H)]
        if mask & 1:
            scales[24] = sqrt(max(pair_sum([m*m for m in signals[key]])/len(rows), 1.e-12))
        return H, cons[rep], prior[rep]+[0.]*len(terms), scales

    def field_ok(v, key):
        args = problem(v['rep'], key, v['mask'])
        stored = witness(*args, v, rows)
        require(all(stored[k] == v[k] for k in stored), 'stored field')
        return stored['in_budget']

    def lower(v, key, mask):
        return dual_bound(*problem(v['rep'], key, mask), sparse(v['dual'], 354))

    expected = {(rep, key, mask) for rep in prior for key in signals
                for mask in ((32, 512, 65535) if key.startswith('p') else (65535,))}
    accepted = []
    for v in report['grid']:
        sig = (v['rep'], v['key'], v['mask'])
        expected.remove(sig)
        valid = field_ok(v, v['key'])
        proof = lower(v, v['key'], v['mask'])
        require(proof['excludes4'] != valid and all(proof[k] == v[k] for k in proof), 'grid proof')
        if valid:
            accepted.append(sig)
    require(not expected and len(accepted) == 5, 'grid coverage')

    shared = report['shared']
    masks = {sum(1 << j for j in chosen) for k in range(4) for chosen in combinations(range(16), k)}
    require(len(masks) == shared['challenged'] == 697 and shared['mask'] == 4107, 'search domain')
    require(shared['terms'] == [report['terms'][j] for j in (0, 1, 3, 12)], 'shared terms')
    for proof in shared['cover']:
        cut = proof['cut']
        require(0 <= cut <= 65535 and not (proof['mask'] & cut), 'cut')
        # Prove infeasibility on the entire complement. All its subsets inherit the bound.
        require(lower(proof, 'count', 65535 ^ cut)['excludes4'], 'cut bound')
        masks = {m for m in masks if m & cut}
    require(not masks, 'uncovered subset')
    require(sorted(v['rep'] for v in shared['accepted']) == sorted(prior), 'both representations')
    for field in shared['accepted']:
        require(field['mask'] == 4107 and field_ok(field, 'count'), 'four-term witness')
    return dict(verified_grid=len(report['grid']), accepted=accepted, verified_cuts=len(shared['cover']),
                smaller_shared_subsets_excluded=697, minimum_common_added_columns=4,
                maximum_count_difference=max(abs(x-y) for x, y in zip(signals['count'], signals['p60h0'])))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE.parent)
    parser.add_argument('--report', type=Path, default=HERE/'route_count.json')
    args = parser.parse_args()
    print(json.dumps(verify_count(args.root, json.loads(args.report.read_bytes())), sort_keys=True))
