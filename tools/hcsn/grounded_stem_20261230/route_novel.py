"""Exact probability-mass replay for the frozen 11/15-step transfer panel."""
import argparse
from itertools import product
import json
from pathlib import Path

from route_belief import HERE, digest, inputs, observer, require
from route_joint import posterior
from route_order import features, kernels

RATES = {'constant': (13, 0), 'drift': (15, 5), 'anti': (13, 15),
         'weak': (11, 2), 'middle': (15, 0), 'late2': (16, 0)}
REPS = ('hcsn', 'ewma')
MEASURES = ('correct', 'repair', 'damage', 'changedFull')


def distribution(xs, name):
    p, h = RATES[name]
    switch = {'middle': len(xs)//2, 'late2': len(xs)-2}.get(name)
    pos = neg = 1
    for i, x in enumerate(xs):
        if i == switch:
            pos, neg = 20*neg, 20*pos
        elif i:
            delta = h*(pos-neg)
            pos, neg = 20*pos-delta, 20*neg+delta
        pos *= p if x == '+' else 20-p
        neg *= p if x == '-' else 20-p
    return pos, neg


def predict(xs, prior, table, bank):
    q, u, sig = posterior(xs), features(xs, table), observer(xs)
    x = [1 if c == '+' else -1 for c in xs]
    head = sum(y*3**(len(xs)-1-i)*4**i for i, y in enumerate(x))
    result = {}
    for r in REPS:
        state = u[r]+q
        out = dict(last=x[-1], majority=sum(x), position=head, observer=sig,
                   prior=prior[r][0]*state[0])
        for name, weights in bank[r].items():
            score = 0.
            for j, w in weights:
                score += state[j]*w
            out[name] = 2*score
        result[r] = out
    return result


def verify(root, doc):
    report = json.loads(digest((HERE/'route_refit.json').read_bytes(),
        '7f9c7df64ee3fd6986ef4771351d0fcec57cc34aef857c7a8d6af7cde612370b'))
    original = json.loads(digest((HERE/'route_joint.json').read_bytes(),
        'a52490d72f8604c8db96dc3b958248a0c82279d30fccba755007b1e8b27425bf'))
    require(doc['schema'] == 'hepta.hcsn.restricted-transfer.v1' and
            doc['fields'] == '48cedf39283cea00a67345460739727225bdeb64' and
            doc['protocol'] == report['protocol'] and
            doc['selected'] == report['selected'] == 1 and doc['histories'] == 34816, 'seal')
    bank = {}
    for r in REPS:
        variants = report['probes'][r]
        bank[r] = {'base48': original['probes'][r]['positive_f32'],
                   'selected': variants[report['selected']]['positive_f32']}
        for item in variants:
            if item['in_budget']:
                bank[r]['mask'+str(item['mask'])] = item['positive_f32']
    _, prior, _ = inputs(root)
    table = kernels(root)
    keys = {r: ['last', 'majority', 'position', 'observer', 'prior', *bank[r]] for r in REPS}

    def blank():
        return {r: {k: [0]*4 for k in keys[r]} for r in REPS}

    def check(archive, computed):
        for r in REPS:
            require(set(archive[r]) == set(keys[r]), 'names')
            for k in keys[r]:
                require([int(archive[r][k][z]) for z in MEASURES] == computed[r][k],
                        ('mass', r, k))

    total, oracle, mixture = 0, 0, 0
    combined = blank()
    for j, n in enumerate((11, 15)):
        panel = doc['panels'][j]
        require(panel['n'] == n and set(panel['groups']) == set(RATES), 'length')
        counts = {k: blank() for k in RATES}
        sums = {k: [0]*3 for k in RATES}
        near = {r: dict.fromkeys(keys[r], 0) for r in REPS}
        for seq in product('-+', repeat=n):
            xs = ''.join(seq)
            mass = {k: distribution(xs, k) for k in RATES}
            scores = predict(xs, prior, table, bank)
            mixed = sum(a-b for a, b in mass.values()) > 0
            for r, row in scores.items():
                for name, value in row.items():
                    near[r][name] += abs(value) <= 1e-12
            for key, (a, b) in mass.items():
                sums[key][0] += a+b
                sums[key][1] += max(a, b)
                sums[key][2] += a if mixed else b
                for r, row in scores.items():
                    base, full = row['prior'] > 0, row['base48'] > 0
                    for name, value in row.items():
                        s = value > 0
                        record = counts[key][r][name]
                        record[0] += a if s else b
                        if s != base:
                            record[1] += a if s else b
                            record[2] += b if s else a
                        if s != full:
                            record[3] += a+b
        require(panel['near'] == near, 'near')
        scale = 20**(2*(15-n))
        for key, (d, best, mix) in sums.items():
            group = panel['groups'][key]
            require(d == int(group['mass']) == 2*20**(2*n-1) and best == int(group['oracle'])
                    and mix == int(group['mixture']), 'Bayes')
            check(group['records'], counts[key])
            total += scale*d
            oracle += scale*best
            mixture += scale*mix
            for r in REPS:
                for k in keys[r]:
                    for i in range(4):
                        combined[r][k][i] += scale*counts[key][r][k][i]
    check(doc['combined'], combined)
    require((total, oracle, mixture) == tuple(int(doc[k]) for k in ('total', 'oracle', 'mixture')),
            'aggregate')
    wins = {r: v['selected'][0] > max(v['prior'][0], v['base48'][0]) for r, v in combined.items()}
    require(wins == doc['wins'] and all(wins.values()) == doc['passes'], 'gate')
    return dict(verified=True, histories=34816, groups=12, gate=doc['passes'], wins=wins)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE.parent)
    parser.add_argument('--check', type=Path, default=HERE/'route_novel.json')
    args = parser.parse_args()
    print(json.dumps(verify(args.root, json.loads(args.check.read_text(encoding='utf-8-sig')))))
