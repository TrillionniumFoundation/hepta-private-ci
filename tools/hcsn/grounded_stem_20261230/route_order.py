"""Exhaustive 12-observation challenge, frozen before running in route_count_ZH.md."""
import argparse
import collections
from io import BytesIO
import itertools
import json
import math
from pathlib import Path
import struct
from zipfile import ZipFile

from route_belief import HERE, augment, digest, inputs, observer, require, score, sparse
from route_count import count_signal, terms_for

SOURCES = {
    'fast': '2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187',
    'slow': '7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316',
}
FAMILIES = {
    'static': (3, 5, None), 'markov': (3, 4, 'markov'),
    'half': (9, 10, 6), 'late': (3, 4, 10), 'early': (3, 5, 2),
}
METHODS = ('prior', 'bank_u0', 'bank_u1', 'bank40', 'count28', 'count40')


def coefficients(x, time):
    """Single-layer, two observed channels, exact parameter layout checked below."""
    dt = .02 + .98/(1 + math.exp(-time))
    y = .825 - .25*x/math.sqrt((x*x+1)/4 + 1e-6)
    z, gap = math.exp(-y), -math.expm1(-y)
    call = gap*gap*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
    call += (640/3711)*(y*math.exp(-4*y)-gap)
    require(0 <= call <= 1 and y > 0, 'specialization')
    put, hit = (1+3*y)*math.exp(-3*y), (.625+.5*y)*z*z
    lam, eq = .5+hit, .5/(.5+hit)
    steady = (3*call+9*put+4*eq*hit)/16
    db, da = math.exp(-.75*dt), math.exp(-lam*dt)
    u = abs(lam-.75)*dt
    g = .75*.25*hit*dt*math.exp(-min(lam, .75)*dt)*(-math.expm1(-u)/u if u else 1.)
    return db, da, g, -math.expm1(-.75*dt)*steady-g*eq, -math.expm1(-lam*dt)*eq


def kernels(root):
    result = []
    for name, checksum in SOURCES.items():
        b = digest((root/'evidence_cell_20261230/results'/f'evidence_{name}.npz').read_bytes(), checksum)
        with ZipFile(BytesIO(b)) as z:
            def vec(key, n):
                a = z.read(key+'.npy')
                require(a[:8] == b'\x93NUMPY\x01\x00' and b"'descr': '<f4'" in a[:128], key)
                return struct.unpack(f'<{n}f', a[128:])
            config = json.loads(json.loads(z.read('metadata.npy')[128:])['config'])
            expect = dict(initial_boundary=.5, initial_ready=.5, dt_min=.02, dt_max=1.,
                          width=4, layers=1, rms_eps=1.e-6, input_dim=32)
            require(all(config[k] == v for k, v in expect.items()), name+' config')
            require(vec('input_projection.weight', 128) == (1.,)+(0.,)*127, 'input')
            require(vec('input_projection.bias', 4) == (0., 1., 0., 0.), 'bias')
            require(vec('blocks.0.drive.weight', 16) == (.25, 0., 0., 0., -.25)+(0.,)*11, 'drive')
            require(not any(vec('blocks.0.drive.bias', 4)) and not any(vec('blocks.0.time.weight', 16)),
                    'drive bias / time')
            time = vec('blocks.0.time.bias', 4)
            require(len(set(time)) == 1, 'time channels')
            result.append({x: coefficients(x, time[0]) for x in (-1, 0, 1)})
    return result


def features(xs, tables):
    values = [1 if ch == '+' else -1 for ch in xs]
    hcsn, ewma = [], []
    for table in tables:
        pairs = []
        for sign in (1, -1):
            b, a = .5, .5
            for x in [*values, 0]:
                db, da, g, rb, ra = table[sign*x]
                b, a = db*b+g*a+rb, da*a+ra
            pairs.append((b, a))
        hcsn.extend(x-y for x, y in zip(*pairs))
        b, a = 0., 0.
        db, da = table[0][:2]
        for x in values:
            b, a = db*b+(1-db)*x, da*a-(1-da)*x
        ewma.extend((db*b, da*a))

    def expand(u):
        return [*u, *(u[i]*u[j]*u[k] for i, j, k in itertools.combinations_with_replacement(range(4), 3))]
    return {'hcsn': expand(hcsn), 'ewma': expand(ewma)}


def fields():
    bank = json.loads(digest((HERE/'route_belief.json').read_bytes(),
                             'e4bda66bf0508b812d2d6d76c353260956c95c5f8277b590a7b3ae6abbfa605a'))
    count = json.loads(digest((HERE/'route_count.json').read_bytes(),
                              '9da2a8819951e1413db6ff4b2813417a3ec8b314265e26b56752644cee3377a6'))
    result = {}
    for rep in ('hcsn', 'ewma'):
        b = bank['probes'][rep]
        short = next(v for v in count['shared']['accepted'] if v['rep'] == rep)
        full = next(v for v in count['grid'] if v['rep'] == rep and v['key'] == 'count')
        plans = [(b['u0*m*m'], 32), (b['u1*m*m'], 512), (b['bank40'], 65535),
                 (short, 4107), (full, 65535)]
        result[rep] = {}
        for key, (v, mask) in zip(METHODS[1:], plans):
            require(v['in_budget'] and v['passed'] == 354, 'uncertified candidate')
            terms = terms_for(mask)
            result[rep][key] = terms, sparse(v['positive_f32'], 24+len(terms), f32=True)
    return result

def predictions(xs, tables, old, stored):
    x = [1 if c == '+' else -1 for c in xs]
    total = sum(x)
    bank, count = observer(xs), count_signal(total)
    # q=1. Softmax keys 0 or (12-t)*log(3/4). Scale all unnormalized
    # weights by 4**11 to preserve the sign exactly at arbitrary ties.
    position = [3**(11-i)*4**i for i in range(12)]
    result = {'last': x[-1], 'majority': total, 'unknown_bank': bank,
              'attention_uniform': total/12,
              'attention_position': sum(w*v for w, v in zip(position, x))/sum(position)}
    for rep, base in features(xs, tables).items():
        result[f'{rep}.prior'] = old[rep][0]*base[0]
        for key, (terms, weights) in stored[rep].items():
            result[f'{rep}.{key}'] = score(augment(base, count if key.startswith('count') else bank,
                                                   terms), weights)
    return result


def joint(xs, p, d, change):
    """Unnormalized joint mass of (x, terminal +) and (x, terminal -)."""
    a, b = 1, 1
    for i, c in enumerate(xs):
        if i > 0 and change == 'markov':
            a, b = 9*a+b, a+9*b
        elif i == change:
            a, b = b, a
        a *= p if c == '+' else d-p
        b *= d-p if c == '+' else p
    return a, b


def integrate(panel, params):
    p, d, change = params
    denominator = 2*d**12*(10**11 if change == 'markov' else 1)
    correct, changed = collections.Counter(), collections.Counter()
    pairs = {m: dict(disagree=0, hcsn_only_correct=0, ewma_only_correct=0,
                     hcsn_lower_risk=None, ewma_lower_risk=None) for m in METHODS}
    total = 0
    for xs, scores in panel:
        pos, neg = joint(xs, p, d, change)
        total += pos+neg
        sign = {key: value > 0 for key, value in scores.items()}
        for key, positive in sign.items():
            correct[key] += pos if positive else neg
            if '.' in key:
                prior = key.split('.')[0]+'.prior'
                changed[key] += (pos+neg)*(positive != sign[prior])
        correct['oracle'] += max(pos, neg)
        for m, rec in pairs.items():
            a, b = sign['hcsn.'+m], sign['ewma.'+m]
            if a != b:
                rec['disagree'] += pos+neg
                rec['hcsn_only_correct'] += pos if a else neg
                rec['ewma_only_correct'] += neg if a else pos
                if pos != neg:
                    key = 'hcsn_lower_risk' if a == (pos > neg) else 'ewma_lower_risk'
                    if rec[key] is None:
                        rec[key] = {'observations': xs, 'plus': pos, 'minus': neg}
    require(total == denominator, 'mass normalization')
    for m, rec in pairs.items():
        gap = correct['hcsn.'+m]-correct['ewma.'+m]
        require(rec['hcsn_only_correct']-rec['ewma_only_correct'] == gap and
                rec['hcsn_only_correct']+rec['ewma_only_correct'] == rec['disagree'], 'pair identity')
    require(correct['attention_uniform'] == correct['majority'], 'uniform attention')
    if change == 6:
        require(2*correct['majority'] == denominator, 'count invariance')
    if change is None:
        require(correct['majority'] == correct['oracle'], 'static optimality')
    require(max(correct.values()) == correct['oracle'], 'oracle')
    return dict(denominator=denominator, correct=dict(correct), vs_prior=dict(changed), pairs=pairs)


def challenge(root):
    rows, prior, _ = inputs(root)
    tables, stored = kernels(root), fields()
    train_error = {rep: 0. for rep in prior}
    for r in rows:
        for rep, h in features(r['observations'], tables).items():
            err = max(abs(x-y) for x, y in zip(h, r['features'][rep]))
            train_error[rep] = max(train_error[rep], err)
    require(max(train_error.values()) <= 1.e-12, 'original features')
    panel = []
    for sequence in itertools.product('-+', repeat=12):
        xs = ''.join(sequence)
        panel.append((xs, predictions(xs, tables, prior, stored)))
    near_zero = {}
    for key in panel[0][1]:
        values = [abs(rec[key]) for _, rec in panel]
        near_zero[key] = dict(minimum=min(values), within_1e_minus12=sum(v <= 1.e-12 for v in values))
    return {'schema': 'hepta.r3.order.v1', 'sequences': len(panel),
            'protocol': 'fb4c28215fa0d09b8878f51536bf4c47f33cc92e',
            'train_feature_max_error': train_error, 'absolute_scores': near_zero,
            'families': {key: integrate(panel, spec) for key, spec in FAMILIES.items()}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE.parent)
    parser.add_argument('--check', type=Path, help='cross-check a separately generated report')
    args = parser.parse_args()
    result = challenge(args.root)
    if args.check:
        reference = json.loads(args.check.read_bytes())
        require(result['families'] == reference['families'], 'joint masses differ')
        for key, stats in result['absolute_scores'].items():
            expected = reference['absolute_scores'][key]
            require(stats['within_1e_minus12'] == expected['within_1e_minus12'] and
                    abs(stats['minimum'] - expected['minimum']) < 1.e-10, 'near-zero cross-check')
    print(json.dumps(result, sort_keys=True, separators=(',', ':')))
