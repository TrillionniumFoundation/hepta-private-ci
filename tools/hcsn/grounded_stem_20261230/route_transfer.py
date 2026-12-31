"""Held-out order enumeration. Python arbitrary-precision mass integration."""
import argparse
from itertools import product
import json
from pathlib import Path

from route_order import HERE, digest, features, inputs, kernels, observer, require, sparse
from route_joint import posterior

LAWS = {'constant': (14, 0), 'drift': (16, 4), 'anti': (12, 16),
        'weak': (11, 1), 'middle': (14, 0), 'late3': (17, 0)}
REPS = ('hcsn', 'ewma')
ORIGINAL = ('prior', 'base48', 'no_post', 'no_base', 'three_only', 'uniform_models')
STORED = 'a52490d72f8604c8db96dc3b958248a0c82279d30fccba755007b1e8b27425bf'
MATCH = '1019735aaed43da248ffe362736d95402262608ff02a0ff0435be38a55326e74'


def load_fields():
    old = json.loads(digest((HERE/'route_joint.json').read_bytes(), STORED))
    matched = json.loads(digest((HERE/'route_match.json').read_bytes(), MATCH))
    weights = {}
    for rep in REPS:
        group = {key: old['probes'][rep] for key in ORIGINAL[1:]}
        group.update({k: v[rep] for k, v in matched['probes'].items()})
        require(len(group) == 14, 'frozen group size')
        for k, v in group.items():
            require(v['in_budget'] and v['passed'] == 354, 'field')
            positive = sparse(v['positive_f32'], 48, f32=True)
            weights[rep+'.'+k] = [(i, w) for i, w in enumerate(positive) if w]
    return [*ORIGINAL, *matched['probes']], weights


def predict(xs, prior, tables, weights):
    h = features(xs, tables)
    q = posterior(xs)
    keep = [x if j//2 in (0, 2, 7) else 0. for j, x in enumerate(q)]
    total = 0.
    for v in keep:
        total += v
    altered = {'no_post': [0.]*24, 'three_only': [x/total for x in keep],
               'uniform_models': [x/(12*(x+q[i ^ 1])) for i, x in enumerate(q)]}
    position = 0
    for i, symbol in enumerate(xs):
        position = 3*position+(1 if symbol == '+' else -1)*4**i
    out = dict(last=1 if xs[-1] == '+' else -1, majority=2*xs.count('+')-len(xs),
               position=position, unknown_bank=observer(xs))
    for rep in REPS:
        out[rep+'.prior'] = h[rep][0]*prior[rep][0]
    for key, nonzero in weights.items():
        rep, mode = key.split('.')
        base = [0.]*24 if mode == 'no_base' else h[rep]
        signal = altered.get(mode, q)
        value = 0.
        for j, w in nonzero:
            value += w*(base[j] if j < 24 else signal[j-24])
        out[key] = 2*value
    return out


def joint(xs, key):
    p, h = LAWS[key]
    forced = {'late3': len(xs)-3, 'middle': len(xs)//2}.get(key)
    a, b = 1, 1
    for j, x in enumerate(xs):
        if j:
            f = 20 if j == forced else h
            a, b = (20-f)*a+f*b, (20-f)*b+f*a
        a *= p if x == '+' else 20-p
        b *= p if x == '-' else 20-p
    return a, b


def evaluate(root):
    tables, (_, prior, _) = kernels(root), inputs(root)
    groups, weights = load_fields()
    keys = ['last', 'majority', 'position', 'unknown_bank',
            *(rep+'.'+k for rep in REPS for k in groups)]
    near = dict.fromkeys(keys, 0)
    totals = dict.fromkeys([*keys, 'oracle'], 0)
    cells, laws = {k: [0, 0, 0] for k in groups}, {}
    for n in (10, 16):
        denom = 2*20**(2*n-1)
        panel = {name: dict(mass=0, correct=dict.fromkeys(totals, 0),
                             changed={k: 0 for k in keys if '.' in k}) for name in LAWS}
        for seq in product('-+', repeat=n):
            xs = ''.join(seq)
            values = predict(xs, prior, tables, weights)
            positive = {k: x > 0 for k, x in values.items()}
            for k, x in values.items():
                near[k] += abs(x) <= 1.e-12
            changed = [k for k in positive if '.' in k and
                       positive[k] != positive[k.split('.')[0]+'.prior']]
            for name, record in panel.items():
                a, b = joint(xs, name)
                record['mass'] += a+b
                correct = record['correct']
                for k in keys:
                    correct[k] += a if positive[k] else b
                correct['oracle'] += max(a, b)
                for k in changed:
                    record['changed'][k] += a+b
        for record in panel.values():
            require(record['mass'] == denom and max(record['correct'].values()) == record['correct']['oracle'],
                    'law or oracle')
            record['mass'] = str(record['mass'])
            for k in totals:
                totals[k] += record['correct'][k]*20**(2*(16-n))
            for group in groups:
                delta = record['correct']['hcsn.'+group]-record['correct']['ewma.'+group]
                cells[group][0 if delta > 0 else 1 if delta < 0 else 2] += 1
            for mode in ('correct', 'changed'):
                record[mode] = {k: str(v) for k, v in record[mode].items()}
        laws[str(n)] = panel
    return dict(schema='hepta.r3.transfer.v1', protocol='d5f5b91bf5faab2705c4bfe74a06e51411be529f',
                fields='30705d970a377873558e9926d83e548f02b38472', sequences=66560,
                near_or_tied_at_1e_minus12=near, wins_H_E_ties=cells,
                equal_weight=dict(mass=str(12*2*20**31), correct={k: str(v) for k, v in totals.items()}),
                laws=laws)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root', type=Path, default=HERE.parent)
    cli.add_argument('--check', type=Path, default=HERE/'route_transfer.json')
    args = cli.parse_args()
    result = evaluate(args.root)
    reference = json.loads(args.check.read_bytes())
    for section, value in result.items():
        require(value == reference[section], 'mismatch in '+section)
    require(result == reference, 'full replay')
    print(json.dumps(dict(sequences=66560, cells=12, all_integer_masses_verified=True,
                          fields=result['fields'], wins_H_E_ties=result['wins_H_E_ties'])))
