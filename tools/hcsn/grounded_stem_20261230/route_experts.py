"""Reconstruct all 14 laws and four streams independently of the JS solver."""
import argparse
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path

from route_order import HERE, augment, count_signal, features, fields, kernels, observer, require, score
from route_stream import dominance
from route_experts_bench import helpers

LAWS = {'S': (11, 0), 'P': (13, 1), 'I': (11, 8), 'L': (11, 0),
        'E': (13, 0), 'A': (11, 15), 'D': (13, 0)}
SEQS = ('SPILEADS', 'SDAELIPS')
FIXED = ['majority', 'last', 'position', 'one_pole', 'hcsn_prior', 'unknown_bank',
         'hcsn_bank40', 'ewma_bank40', 'hcsn_count28', 'ewma_count28', 'pair0', 'four0']
ONLINE = ['pair', 'four', 'threshold', 'hcsn_gate', 'pole_gate']
METHODS = FIXED+ONLINE
UNIT = 10**9


def joint(x, task):
    p, h = LAWS[task]
    n = len(x)
    flip = {'L': [n], 'E': [n-1], 'D': [n//2+1, n-1]}.get(task, [])
    a, b = 1, 1
    for j, t in enumerate(x, 1):
        if j > 1:
            s = 16 if j in flip else h
            a, b = (16-s)*a+s*b, s*a+(16-s)*b
        a *= p if t > 0 else 16-p
        b *= p if t < 0 else 16-p
    return a, b


def votes(x, tables, stored, fixed, adaptive, bits):
    n, k, last = len(x), sum(x), x[-1]
    xs = ''.join('+' if v > 0 else '-' for v in x)
    state = features(xs, tables)
    z = {'majority': k > 0, 'last': last > 0,
         'position': sum(v*3**(n-i-1)*4**i for i, v in enumerate(x)) > 0,
         'one_pole': state['ewma'][0] > 0, 'hcsn_prior': state['hcsn'][0] > 0}
    require(all(fn(x) == z[key] for key, fn in fixed.items()), 'prior mismatch')
    m = observer(xs)
    z['unknown_bank'] = m > 0
    for rep, h in state.items():
        for key, signal in (('bank40', m), ('count28', count_signal(k))):
            terms, w = stored[rep][key]
            z[rep+'_'+key] = score(augment(h, signal, terms), w) > 0

    # Multiply the literal template likelihoods. No power-table indexing here.
    def delta(template):
        a, b = 1, 1
        for v, ideal in zip(x, template):
            if v == ideal:
                a *= 3
            else:
                b *= 3
        return a-b

    s = delta([1]*n)
    l = delta([-1]*(n-1)+[1])
    a = delta([(-1)**(n-1-j) for j in range(n)])
    i = last*2**n
    z['pair0'] = s+l > 0
    z['four0'] = s+l+a+i > 0
    require(z['pair0'] == z['last'], 'symmetric template identity')
    bits['maximum_state'] = max(bits['maximum_state'], abs(k), abs(2*last-k))
    gates = []
    for d in range(-3, 4):
        p, q = 3**max(0, d)*s, 3**max(0, -d)*l
        ways = {name: fn(x, d)[0] for name, fn in adaptive.items()}
        require(ways['pair'] == (p+q > 0) and ways['four'] == (p+q+a+i > 0), 'likelihood signs')
        bits['maximum_intermediate'] = max(bits['maximum_intermediate'],
            max(map(abs, [p, q, s, l, a, i, p+q, p+q+a, p+q+a+i, s+l, s+l+a+i])))
        bits['all_reduced_pair_matches'] += 1
        gates.append(ways)
    return z, gates, last*(k-last) > 0


def census(n, tables, stored, fixed, adaptive, bits):
    panel = {t: dict(up=0, mass=0, correct={k: [0]*7 for k in METHODS}) for t in LAWS}
    for x in product((-1, 1), repeat=n):
        z, gates, inc = votes(x, tables, stored, fixed, adaptive, bits)
        for t, record in panel.items():
            a, b = joint(x, t)
            record['mass'] += a+b
            record['up'] += (a+b)*inc
            correct = record['correct']
            for key in FIXED:
                correct[key][0] += a if z[key] else b
            for slot, gate in enumerate(gates):
                for key in ONLINE:
                    correct[key][slot] += a if gate[key] else b
    for v in panel.values():
        require(v['mass'] == 2*16**(2*n-1), 'law mass')
        for key in FIXED:
            v['correct'][key] = v['correct'][key][:1]*7
    return panel

def stream(panel, seq):
    # Accumulate per-state occupancy before evaluating any expert.
    dist, total = [0, 0, 0, 1, 0, 0, 0], 1
    blocks = {key: [] for key in METHODS}
    for t in seq:
        row = panel[t]
        mass, up = row['mass'], row['up']
        visits = [0]*7
        for _ in range(24):
            visits = [p*mass+v for p, v in zip(visits, dist)]
            nxt = [0]*7
            for j, v in enumerate(dist):
                nxt[min(j+1, 6)] += v*up
                nxt[max(j-1, 0)] += v*(mass-up)
            total *= mass
            dist = nxt
        require(sum(dist) == total and sum(visits)*mass == 24*total, 'occupancy')
        for key, correct in row['correct'].items():
            blocks[key].append(F(sum(v*c for v, c in zip(visits, correct)), 24*total))
    return blocks


def verify(root, report):
    require(report['protocol'] == 'f21acac04807b551d2be26590e2dfc7b41f8ba7d', 'protocol')
    tables, stored = kernels(root), fields()
    fixed, adaptive, packed = helpers(root)
    bits = dict(maximum_state=0, maximum_intermediate=0, all_reduced_pair_matches=0)
    fixed_vectors = {key: [] for key in FIXED}
    flows = {key: [] for key in METHODS}
    for n in (8, 14):
        panel = census(n, tables, stored, fixed, adaptive, bits)
        expected = report['results'][str(n)]
        for t, row in panel.items():
            target = expected['families'][t]
            require(str(row['mass']) == target['mass'] and str(row['up']) == target['up'], 'mass')
            for key in METHODS:
                acc = F(row['correct'][key][3], row['mass'])
                require(acc*UNIT//1 == target['accuracy_e9'][key], ('accuracy', n, t, key))
                if key in FIXED:
                    fixed_vectors[key].append(acc)
        for seq in SEQS:
            for key, blocks in stream(panel, seq).items():
                mean = sum(blocks)/len(seq)
                flows[key].append(mean)
                require([v*UNIT//1 for v in [mean, *blocks]] == expected['streams'][seq][key],
                        ('integration', n, seq, key))
    require(bits == report['bits'] and bits['maximum_intermediate'] < 2**31, 'integer widths')
    require(dominance(fixed_vectors) == report['fixed_dominance'], 'fixed dominance')
    require(dominance(flows) == report['flow_dominance'], 'stream dominance')
    return dict(checked_sequences=16640, checked_laws=14, checked_streams=4,
                reduced_pair_comparisons=bits['all_reduced_pair_matches'], packed=packed,
                pair_minus_last_pp=[float(100*(a-b)) for a, b in zip(flows['pair'], flows['last'])])


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root', type=Path, default=HERE.parent)
    cli.add_argument('--report', type=Path, default=HERE/'route_experts.json')
    args = cli.parse_args()
    print(json.dumps(verify(args.root, json.loads(args.report.read_bytes())), sort_keys=True))
