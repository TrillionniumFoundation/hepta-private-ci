"""Independent leaf-to-root controlled-law replay, subset checks and exact decomposition."""
import argparse
from collections import defaultdict
from fractions import Fraction
from itertools import permutations
import json
from pathlib import Path

from route_belief import HERE, constraints, digest, inputs, require, witness
from route_order import features, kernels
from route_joint import posterior, pair_rms
from route_transfer import REPS, LAWS, STORED, joint

IDS = (0, 2, 7)


def signs(i, n):
    return format(i, '0'+str(n)+'b').translate(str.maketrans('01', '-+'))


def subset(field, mask):
    return [(i, w) for i, w in field['positive_f32']
            if i < 24 or mask & (1 << IDS.index((i-24)//2))]


def validate_training(original, certificate, field):
    rows, prior, plans = original
    q = [posterior(r['observations']) for r in rows]
    scales = [pair_rms(col) for col in zip(*q)]
    for rep in REPS:
        features_ = [r['features'][rep]+v for r, v in zip(rows, q)]
        con = constraints(rows, rep, prior[rep], plans[rep])
        for mask in range(8):
            w = {'positive_f32': subset(field[rep], mask)}
            score = witness(features_, con, prior[rep]+[0.]*24, plans[rep]['rms']+scales, w, rows)
            require(score == certificate[rep][mask], 'training subset')


def compress(leaves, report):
    """Conditional leaf probabilities and transition classes using explicit fractions."""
    n = len(report['counts'])-1
    require(len(leaves) == 2**n, 'size')
    size = [a+b for a, b in leaves]
    require(sum(size) == int(report['mass']) and
            sum(max(v) for v in leaves) == int(report['bayes']), 'Bayes mass')
    nodes = [Fraction(a, a+b) for a, b in leaves]
    groups = defaultdict(list)
    for i, ((a, b), y) in enumerate(zip(leaves, nodes)):
        xs = signs(i, n)
        groups[(xs.count('+'), xs[-1])].append((a, b, y))
    best = sum(max(sum(a for a, _, _ in group), sum(b for _, b, _ in group))
               for group in groups.values())
    collisions = sum(len({p for _, _, p in g}) > 1 for g in groups.values())
    require(best == int(report['coarseBayes']) and len(groups) == report['coarseClasses']
            and collisions == report['collisions'], 'coarse counter')
    if report['witness']:
        seen = []
        for key in ('one', 'two'):
            w = report['witness'][key]
            i = int(w['xs'].translate(str.maketrans('-+', '01')), 2)
            require(leaves[i] == (int(w['a']), int(w['b'])), 'counterexample')
            seen.append((w['xs'].count('+'), w['xs'][-1], nodes[i]))
        require(seen[0][:2] == seen[1][:2] and
                (seen[0][2]-.5)*(seen[1][2]-.5) < 0, 'decision')
    for depth in range(n, -1, -1):
        index = dict.fromkeys(nodes)
        require(len(index) == report['counts'][depth], 'level size')
        ids = {key: j for j, key in enumerate(index)}
        if depth:
            nodes = [(Fraction(size[i+1], size[i]+size[i+1]), ids[nodes[i]], ids[nodes[i+1]])
                     for i in range(0, len(nodes), 2)]
            size = [a+b for a, b in zip(size[::2], size[1::2])]


def supports(n, record):
    values = []
    mixed = [(0, 0)]*(2**n)
    for k in LAWS:
        leaves = [joint(signs(i, n), k) for i in range(2**n)]
        compress(leaves, record['byFamily'][k])
        values.append(leaves)
        mixed = [(a+c, b+d) for (a, b), (c, d) in zip(mixed, leaves)]
    compress(mixed, record['hidden'])
    require(sum(sum(max(x) for x in t) for t in values) == int(record['oracle']), 'oracle')
    return values


def phi6(score):
    values = [0, 0, 0]
    for perm in permutations(range(3)):
        mask = 0
        for choice in perm:
            new = mask | (1 << choice)
            values[choice] += score[new]-score[mask]
            mask = new
    return values


def verify_counts(w, reference):
    require(w[0] == int(reference['prior']) and w[1] == int(reference['three']), 'controls')
    require(phi6(w[2:10]) == list(map(int, reference['phi6'])), 'Shapley')
    for i, v in enumerate(reference['scores']):
        require([int(v[k]) for k in ('correct', 'repair', 'damage', 'changedFull')] ==
                [w[2+i+8*j] for j in range(4)], 'masses')


def panel(n, values, record, weights, tables, prior):
    acc = {k: {r: [0]*34 for r in REPS} for k in LAWS}
    minimum = 1.
    for i in range(2**n):
        xs = signs(i, n)
        raw, q = features(xs, tables), posterior(xs)
        den = 0.
        for j, value in enumerate(q):
            if j//2 in IDS:
                den += value
        for rep in REPS:
            h = raw[rep]+q
            out = []
            for choice in weights[rep]:
                v = 0.
                for j, w in choice:
                    v += h[j]*w
                out.append(v > 0)
                minimum = min(minimum, 2*abs(v))
            v = 0.
            for j, w in weights[rep][-1]:
                v += w*(h[j] if j < 24 else h[j]/den)
            previous = h[0]*prior[rep][0] > 0
            for key, law in zip(LAWS, values):
                a, b = law[i]
                z = acc[key][rep]
                z[0] += a if previous else b
                z[1] += a if v > 0 else b
                for j, state in enumerate(out):
                    z[2+j] += a if state else b
                    if state != previous:
                        z[10+j] += a if state else b
                        z[18+j] += b if state else a
                    if state != out[7]:
                        z[26+j] += a+b
    require(abs(minimum-record['min']) <= 1.e-12 and minimum > 1.e-12, 'F64 sign')
    for name in LAWS:
        for rep in REPS:
            verify_counts(acc[name][rep], record['groups'][name][rep])
    return acc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE.parent)
    parser.add_argument('--check', type=Path, default=HERE/'route_law.json')
    args = parser.parse_args()
    result = json.loads(args.check.read_text(encoding='utf-8-sig'))
    require(result['schema'] == 'hepta.hcsn.controlled-law.v1' and
            result['protocol'] == '39fd846ae794ed3567ba96a087c0caf62abbe601' and
            tuple(result['order']) == IDS, 'protocol')
    original = inputs(args.root)
    tables = kernels(args.root)
    field = json.loads(digest((HERE/'route_joint.json').read_bytes(), STORED))['probes']
    validate_training(original, result['training'], field)
    weights = {rep: [subset(field[rep], mask) for mask in range(8)] for rep in REPS}
    totals = {r: [0]*34 for r in REPS}
    modes = {'known': 0, 'hidden': 0, 'coarse': 0}
    for i, n in enumerate((10, 16)):
        spec, data = result['laws'][i], result['panels'][i]
        require(spec['n'] == data['n'] == n and int(data['mass']) == 2*20**(2*n-1), 'length')
        values = supports(n, spec)
        z = panel(n, values, data, weights, tables, original[1])
        f = 20**(2*(16-n))
        for name in LAWS:
            for rep in REPS:
                for j, v in enumerate(z[name][rep]):
                    totals[rep][j] += v*f
        modes['known'] += int(spec['oracle'])*f
        modes['hidden'] += int(spec['hidden']['bayes'])*f
        modes['coarse'] += int(spec['hidden']['coarseBayes'])*f
    combo = result['combined']
    require(int(combo['mass']) == 24*20**31 and
            combo['model'] == {k: str(v) for k, v in modes.items()}, 'limits')
    for rep in REPS:
        verify_counts(totals[rep], combo['representations'][rep])
    ex = result['example']
    require(ex['denominator'] == 2 and ex['aligned'] == [1, 0, 0, 1]
            and ex['opposed'] == [0, 1, 1, 0], 'negative control')
    print(json.dumps(dict(ok=True, histories=66560, subsets=16, laws_per_length=7,
                          all_class_counts_verified=True)))


if __name__ == '__main__':
    main()
