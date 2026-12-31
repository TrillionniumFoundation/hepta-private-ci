"""Independent integer replay of the frozen two-expert feedback experiment."""
import argparse
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path

from route_order import HERE, augment, count_signal, features, fields, inputs, kernels, observer, require, score

TASKS = {'S': (5, 0), 'M': (6, 1), 'F': (6, 4), 'L': (6, 0), 'A': (7, 7)}
STREAMS = ('SMFLAS', 'SALFMS')
MODES = ['true', 'noise', 'one', 'three', 'seven']
EXPERTS = ['last', 'position', 'one_pole', 'hcsn_prior', 'unknown_bank',
           'hcsn_bank40', 'ewma_bank40', 'hcsn_count28', 'ewma_count28']
UNIT = 10**9


def tail_law(p, h):
    r, q = F(p-4, 4), F(4-h, 4)
    tau = r*r*q
    rho = [F(1), F(0), r*q, r*q*tau, r*q*(3*tau-tau**3)/2]
    # Start from + and sum all observed tails. Product of a hidden transition
    # and an emission contributes a factor of 1/64 per step.
    total = [0, 0, 0]
    for x in product((-1, 1), repeat=7):
        a, b = 1, 0
        for bit in x:
            a, b = a*(8-h)+b*h, b*(8-h)+a*h
            a *= p if bit > 0 else 8-p
            b *= p if bit < 0 else 8-p
        majority = 1 if sum(x[j]*x[j+1] for j in (1, 3, 5)) > 0 else -1
        for i, proxy in enumerate((x[0], x[0]*x[1]*x[2], x[0]*majority)):
            total[i] += proxy*(a+b)
    require([F(t, 64**7) for t in total] == rho[2:], 'tail likelihood')
    return rho


def classify(x, tables, stored):
    n = len(x)
    xs = ''.join('+' if t > 0 else '-' for t in x)
    state = features(xs, tables)
    one_pole, decay = 0., tables[0][0][0]
    for t in x:
        one_pole = decay*one_pole+t
    require((one_pole > 0) == (state['ewma'][0] > 0), 'one-pole parity')
    position = sum(v*3**(n-i-1)*4**i for i, v in enumerate(x))
    m, k = observer(xs), count_signal(sum(x))
    scores = dict(last=x[-1], position=position, one_pole=one_pole,
                  hcsn_prior=state['hcsn'][0], unknown_bank=m)
    for rep, h in state.items():
        for key, signal in (('bank40', m), ('count28', k)):
            terms, positive = stored[rep][key]
            scores[rep+'_'+key] = score(augment(h, signal, terms), positive)
    return [key for key, value in scores.items() if (value > 0) != (sum(x) > 0)]


def law(x, task):
    p, h = TASKS[task]
    a, b = 1, 1
    for j, v in enumerate(x):
        if j:
            flip = 8 if task == 'L' and j == len(x)-1 else h
            a, b = (8-flip)*a+flip*b, (8-flip)*b+flip*a
        a *= p if v > 0 else 8-p
        b *= p if v < 0 else 8-p
    return (a, b) if sum(x) > 0 else (b, a)


def census(n, tables, stored):
    panel = {t: {'mass': 0, 'C': 0, 'rho': tail_law(*p),
                 'pair': {k: [0, 0] for k in EXPERTS}} for t, p in TASKS.items()}
    for x in product((-1, 1), repeat=n):
        different = classify(x, tables, stored)
        for task, r in panel.items():
            yes, no = law(x, task)
            r['mass'] += yes+no
            r['C'] += yes
            for key in different:
                r['pair'][key][0] += yes
                r['pair'][key][1] += no
    require(all(r['mass'] == 2*8**(2*n-1) for r in panel.values()), 'mass')
    return panel


def params(r, key, idx):
    a, b = r['pair'][key]
    C, rho = r['C'], r['rho'][idx]
    # Use a mode-specific denominator, independent of the CJS common denominator.
    den = 2*r['mass']*rho.denominator
    up = (a+b)*rho.denominator+(a-b)*rho.numerator
    down = (a+b)*rho.denominator-(a-b)*rho.numerator
    return C, C-a+b, up, down, den


def stationary(r, key, idx):
    C, B, up, down, den = params(r, key, idx)
    require(up >= 0 and down >= 0 and up+down <= den, 'chain')
    if up+down == 0:
        return F(C, r['mass'])
    pi = [up**j * down**(6-j) for j in range(7)]
    require(all(pi[j]*up == pi[j+1]*down for j in range(6)), 'detailed balance')
    return F(C*sum(pi[3:])+B*sum(pi[:3]), r['mass']*sum(pi))


def stream(panel, seq, key, idx):
    # Distribution is propagated by scattering each source state's mass.
    dist = [0, 0, 0, 1, 0, 0, 0]
    weight = 1
    blocks, slices, allow = [], [], []
    for t in seq:
        r = panel[t]
        C, B, up, down, den = params(r, key, idx)
        allow.append((C, B))
        chunks = []
        for _ in range(4):
            num = 0
            for _ in range(8):
                num = num*den+C*sum(dist[3:])+B*sum(dist[:3])
                denominator = weight*r['mass']
                new = [0]*7
                for j, v in enumerate(dist):
                    new[min(j+1, 6)] += up*v
                    new[max(j-1, 0)] += down*v
                    new[j] += (den-up-down)*v
                dist, weight = new, weight*den
            require(sum(dist) == weight, 'state mass')
            chunks.append(F(num, 8*denominator))
        blocks.append(sum(chunks)/4)
        slices.extend([chunks[0], chunks[-1], blocks[-1]])
    mean = sum(blocks)/len(seq)
    mass = len(seq)*panel['S']['mass']
    baseline = F(max(map(sum, zip(*allow))), mass)
    oracle = F(sum(max(pair) for pair in allow), mass)
    require(mean <= oracle, 'oracle')
    return mean, [int(v*UNIT//1) for v in [mean, mean-baseline, oracle-mean, *slices]]


def dominance(candidates):
    result = {}
    for key, values in candidates.items():
        strict, weak = [], []
        for other, compare in candidates.items():
            if all(x > y for x, y in zip(values, compare)):
                strict.append(other)
            elif values != compare and all(x >= y for x, y in zip(values, compare)):
                weak.append(other)
        result[key] = dict(strict=strict, weak=weak)
    return result


def experiment(root):
    _, old, _ = inputs(root)
    require(all(v[0] > 0 and not any(v[1:]) for v in old.values()), 'prior')
    tables, stored = kernels(root), fields()
    results, fixed, online = {}, {}, {}
    strict, tied = 0, 0
    for n in (9, 13):
        panel = census(n, tables, stored)
        families, runs = {}, {}
        for t, r in panel.items():
            D = r['mass']
            fixed.setdefault('majority', []).append(F(r['C'], D))
            detail = {}
            for key in EXPERTS:
                a, b = r['pair'][key]
                acc = F(r['C']-a+b, D)
                fixed.setdefault(key, []).append(acc)
                stable = [stationary(r, key, idx) for idx in range(len(MODES))]
                if a != b and t != 'F':
                    require(stable[4] > stable[3], 'strict stationary gain')
                    strict += 1
                else:
                    require(stable[4] == stable[3], 'stationary equality')
                    tied += 1
                detail[key] = dict(C_only=str(a), B_only=str(b), fixed_e9=acc*UNIT//1,
                                   stationary_e9=[v*UNIT//1 for v in stable])
            families[t] = dict(mass=str(D), majority=str(r['C']),
                               rho_e24=[int(v*2**24) for v in r['rho']], experts=detail)
        for seq in STREAMS:
            runs[seq] = {}
            for key in ['majority', *EXPERTS]:
                values = {t: v for t, v in zip(TASKS, fixed[key][-len(TASKS):])}
                mean = sum(values[t] for t in seq)/len(seq)
                online.setdefault('fixed/'+key, []).append(mean)
            for key in EXPERTS:
                for idx, mode in enumerate(MODES):
                    label = mode+'/'+key
                    mean, record = stream(panel, seq, key, idx)
                    runs[seq][label] = record
                    if mode != 'true':
                        online.setdefault(label, []).append(mean)
        results[str(n)] = dict(families=families, streams=runs)
    return dict(schema='hepta.r3.stream.v1', protocol='271f0e05ce983803ea09a35b24977e3b3582871c',
                modes=MODES, strict_stationary=strict, tied_stationary=tied, results=results,
                fixed_dominance=dominance(fixed), flow_dominance=dominance(online))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE.parent)
    parser.add_argument('--check', type=Path, help='compare the full integer record')
    args = parser.parse_args()
    report = experiment(args.root)
    if args.check:
        expected = json.loads(args.check.read_bytes())
        for key, value in report.items():
            require(expected[key] == value, 'mismatch in '+key)
        require(expected == report, 'schema')
    print(json.dumps(report, separators=(',', ':')))
