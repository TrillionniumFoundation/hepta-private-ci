"""Rebuild R3 TRAIN constraints and verify exact lower bounds and F32 edits.

Python >= 3.9, standard library only. No optimization, downloads or hidden panels.
"""
import argparse
from fractions import Fraction as F
import gzip
from hashlib import sha256
from io import BytesIO
from itertools import combinations_with_replacement as combinations, product
import json
from math import isfinite, prod, sqrt
from pathlib import Path
from struct import pack, unpack
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ARCHIVE = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
TRAIN = "4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea"
REACH = "65b5a2b39b47715dffcd5c21ce7462b79b450877a8deb2e92ef59321c06053c7"
SOURCE = "262c60a466afea693a9f62fbd78ac3e319be8752"
D, B = 10**12, 2**384
TERMS = [(4,)] + [t for t in combinations(range(5), 3) if 4 in t]
GRID = tuple(product((.6, .75, .9), (0., .02, .1, .3)))


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def observer(xs, grid=GRID):
    """Filter joint mass P(model, current state | observations) online."""
    masses = [(1., 1.) for _ in grid]
    for x in xs:
        require(x in ('+', '-'), 'bad observation')
        norm = 0.
        for j, (p, h) in enumerate(grid):
            a, b = masses[j]
            pos = ((1-h)*a + h*b) * (p if x == '+' else 1-p)
            neg = ((1-h)*b + h*a) * (p if x == '-' else 1-p)
            masses[j] = pos, neg
            norm += pos + neg
        masses = [(a/norm, b/norm) for a, b in masses]
    score = 0.
    for a, b in masses:
        score += a-b
    return score


def designs():
    yield 'original', []
    for term in TERMS:
        yield '*'.join('m' if k == 4 else f'u{k}' for k in term), [term]
    for key in ('bank40', 'single40', 'ema40'):
        yield key, TERMS
    yield 'quintic80', list(combinations(range(4), 5))


def augment(base, m, terms):
    u = [*base[:4], m]
    return [*base, *(prod(u[j] for j in t) for t in terms)]


def score(row, positive):
    result = 0.
    for x, w in zip(row, positive):
        result += x*w
    return result * 2


def readout(base, observations, field, design):
    """Use a verified field on an external 24-feature stream and +/- observations."""
    require(len(base) == 24 and design in ('bank40', 'u0*m*m', 'u1*m*m'), 'design')
    require(field['in_budget'] and field['passed'] == 354, 'uncertified')
    row = augment(base, observer(observations), dict(designs())[design])
    positive = sparse(field['positive_f32'], len(row), f32=True)
    return score(row, positive)


def digest(blob, expected):
    require(sha256(blob).hexdigest() == expected, 'digest mismatch')
    return blob


def inputs(root):
    raw = digest((root/'task_edit_20261230_r2/results/TASK_EDIT_RESULTS.zip').read_bytes(), ARCHIVE)
    reach = digest((root/'task_margin_edit_20261230_r3/results/REACHABILITY_V1.json').read_bytes(), REACH)
    with ZipFile(BytesIO(raw)) as z:
        train = digest(z.read('results/TRAIN_EPISODES.jsonl.gz'), TRAIN)
        priors = z.read('results/FIELDS.npz')
    rows = [json.loads(r) for r in gzip.decompress(train).splitlines()]
    require(len(rows) == 384 and all(r['split'] == 'train' for r in rows), 'TRAIN')
    require(len({r['seed'] for r in rows}) == 192, 'mirrored groups')
    require(len({r['row_id'] for r in rows}) == 384, 'row ids')
    old = {}
    with ZipFile(BytesIO(priors)) as fields:
        for rep in ('hcsn', 'ewma'):
            b = fields.read(rep+'_prior.npy')
            require(b[:8] == b'\x93NUMPY\x01\x00' and b"'descr': '<f4'" in b[:128], 'prior dtype')
            a = unpack('<48f', b[128:])
            require(tuple(-x for x in a[:24]) == a[24:] and a[24] > 0 and not any(a[25:]), 'prior')
            old[rep] = [2*x for x in a[24:]]
    return rows, old, json.loads(reach)['probes']


def pair_sum(x):
    n = len(x)
    if n < 8:
        s = 0.
        for v in x:
            s += v
        return s
    if n > 128:
        k = (n//2)//8*8
        return pair_sum(x[:k]) + pair_sum(x[k:])
    r = x[:8]
    for i in range(8, n-n%8):
        r[i%8] += x[i]
    s = ((r[0]+r[1])+(r[2]+r[3])) + ((r[4]+r[5])+(r[6]+r[7]))
    for v in x[n-n%8:]:
        s += v
    return s


def rms(col):
    ss = 0.
    for x in col:
        ss += x*x
    return sqrt(max(ss/len(col), 1.e-12))


def constraints(rows, rep, w, probe):
    old = [r['features'][rep][0]*w[0] for r in rows]
    wrong = sorted({r['seed'] for r, v in zip(rows, old)
                    if r['kind'] == 'static' and (1 if v > 0 else -1) != r['label']})
    chosen = wrong[:4]
    require(len(wrong) == 19 and chosen == probe['selected_seeds'], 'wrong seeds')
    ix, signs, mu, targets = [], [], [], []
    for i, (r, v) in enumerate(zip(rows, old)):
        static = r['kind'] == 'static'
        pred = 1 if v > 0 else -1
        target = static and r['seed'] in chosen
        if static and not target and pred != r['label']:
            continue
        if target:
            targets.append(i)
        ix.append(i)
        signs.append(r['label'] if target else pred)
        mu.append(.0001 if target else max(.0001, .05*abs(v)))
    require(len(ix) == 354 and len(targets) == 8, 'constraint count')
    require(sum(r['kind'] == 'static' for r in rows) == 128, 'static count')
    require(ix == probe['constraint_row_indices'] and signs == probe['constraint_signs']
            and mu == probe['required_margins'] and targets == probe['selected_target_row_indices'],
            'R3 constraint reconstruction')
    return ix, signs, mu


def sparse(pairs, n, f32=False):
    out, last = [0.]*n, -1
    for j, v in pairs:
        require(type(j) is int and last < j < n and isfinite(v) and v != 0, 'sparse order')
        if f32:
            require(unpack('<f', pack('<f', v))[0] == v, 'non-F32 coefficient')
        else:
            require(v > 0, 'negative dual')
        out[j] = v
        last = j
    return out


def dual_bound(H, constraints_, w, scales, multipliers):
    ix, signs, mu = constraints_
    projection, objective = [F(0)]*len(w), F(0)
    require(len(multipliers) == len(ix), 'dual length')
    for i, s, margin, mult in zip(ix, signs, mu, multipliers):
        require(mult >= 0, 'dual sign')
        if mult:
            v = F(mult)
            objective += F(margin)*v
            for j, x in enumerate(H[i]):
                projection[j] += s*F(x)*v
    objective -= sum(F(p)*c for p, c in zip(w, projection))
    factor = max([F(1)] + [abs(c)/F(t) for c, t in zip(projection, scales)])
    bound = objective/factor
    return {'lower_e12': int(bound*D//1), 'excludes4': bound > 4}


def integer(x):
    n, d = x.as_integer_ratio()
    require(B % d == 0, 'dyadic exponent')
    return n*(B//d)


def witness(H, constraints_, w, scales, field, rows):
    ix, signs, mu = constraints_
    signed = {i: (s, integer(m)) for i, s, m in zip(ix, signs, mu)}
    positive = sparse(field['positive_f32'], len(w), f32=True)
    weights = [2*integer(x) for x in positive]
    cost = sum(abs(x-integer(p))*integer(t) for x, p, t in zip(weights, w, scales))
    gaps, statics, moved = [], 0, 0
    for i, (h, r) in enumerate(zip(H, rows)):
        terms = [integer(v)*x for v, x in zip(h, weights)]
        exact = sum(terms)
        error = sum(map(abs, terms))//2**42 + 2
        f = score(h, positive)
        require(abs(integer(f)*B-exact) <= error, 'F64 evaluation')
        if i in signed:
            s, m = signed[i]
            gaps.append(s*exact-error-m*B)
        pred = 1 if f > 0 else -1
        if r['kind'] == 'static':
            statics += pred == r['label']
        else:
            moved += pred != (1 if h[0] > 0 else -1)
    return dict(cost_upper_e12=-((-cost*D)//B**2), gap_lower_e12=min(gaps)*D//B**2,
                passed=sum(v >= 0 for v in gaps), statics=statics, moved=moved,
                in_budget=cost <= 4*B**2 and min(gaps) >= 0)


def replay(rows, rep, observations, terms, field):
    """Swap in the independently rebuilt observer at inference, without a refit."""
    positive = sparse(field['positive_f32'], field['dimension'], f32=True)
    differences, zeroed, inverted = 0, 0, 0
    for r, m in zip(rows, observations):
        base = r['features'][rep]
        a = score(augment(base, m, terms), positive)
        saved = r['scores']['unknown_bayes']
        b = score(augment(base, saved, terms), positive)
        c = score(augment(base, 0., terms), positive)
        d = score(augment(base, -saved, terms), positive)
        zeroed += (b > 0) != (c > 0)
        inverted += (b > 0) != (d > 0)
        differences += (a > 0) != (b > 0)
    require(differences == 0, 'independent observer changed predictions')
    return {'zero_m_changes': zeroed, 'negate_m_changes': inverted}


def verify(root, report):
    rows, prior, probes = inputs(root)
    require(report['schema'] == 'hepta.r3.train.belief.v1' and report['main'] == SOURCE
            and report['budget'] == 4 and report['archive_sha256'] == ARCHIVE
            and report['train_member_sha256'] == TRAIN and report['reach_sha256'] == REACH,
            'metadata')
    bank = [r['scores']['unknown_bayes'] for r in rows]
    rebuilt = [observer(r['observations']) for r in rows]
    approx = max(abs(x-y) for x, y in zip(bank, rebuilt))
    require(approx < 1.e-12 and approx == report['posterior_max_error'], 'posterior')
    single = [observer(r['observations'], ((.75, .02),)) for r in rows]
    ema = []
    for r in rows:
        m = 0.
        for x in r['observations']:
            m = (31*m + (1 if x == '+' else -1))/32
        ema.append(m)
    outcomes = {}
    for rep in ('hcsn', 'ewma'):
        base = [r['features'][rep] for r in rows]
        fields = report['probes'][rep]
        probe = probes[rep]
        constraints_ = constraints(rows, rep, prior[rep], probe)
        ix, signs, mu = constraints_
        failed = sum(bank[i]*s < m for i, s, m in zip(ix, signs, mu))
        require(failed == report['belief_alone_failures'] == 16, 'belief alone')
        require(set(fields) == set(dict(designs())), 'designs')
        passed, rejected, failures, ablations = [], [], {}, {}
        for key, terms in designs():
            signal = single if key == 'single40' else ema if key == 'ema40' else bank
            H = [augment(b, m, terms) for b, m in zip(base, signal)]
            scales = [rms(col) for col in zip(*H)]
            if terms and terms[0] == (4,):
                scales[24] = sqrt(max(pair_sum([m*m for m in signal])/len(signal), 1.e-12))
            w = prior[rep] + [0.]*len(terms)
            field = fields[key]
            require(scales[:24] == probe['rms'] and len(w) == field['dimension'], 'coordinates')
            multipliers = sparse(field['dual'], 354)
            bound = dual_bound(H, constraints_, w, scales, multipliers)
            check = witness(H, constraints_, w, scales, field, rows)
            require(all(field[k] == v for k, v in {**bound, **check}.items()), (rep, key, 'certificate'))
            if key in ('original', 'm'):
                old = probe['exact_required_margin_dual']['unscaled_nonnegative_multipliers']
                require(dual_bound(H, constraints_, w, scales, old) == field['archived_dual'], 'old dual')
            require(bound['excludes4'] != check['in_budget'], 'incomplete certificate')
            if check['passed'] != 354:
                failures[key] = check['passed']
            if check['in_budget']:
                ablations[key] = replay(rows, rep, rebuilt, terms, field)
                passed.append(key)
            else:
                rejected.append(key)
        require(passed == ['u0*m*m', 'u1*m*m', 'bank40'] and len(rejected) == 18, 'unexpected outcome')
        outcomes[rep] = {'accepted': passed, 'proved_over_budget': len(rejected),
                         'no_refit_ablations': ablations,
                         'f32_margins_passed_when_incomplete': failures}
    return {'verified_train_only': True, 'stored_observer_max_error': approx,
            'accepted_replay_prediction_changes': 0, 'probes': outcomes}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE.parent, help='tools/hcsn directory')
    parser.add_argument('--report', type=Path, default=HERE/'route_belief.json')
    args = parser.parse_args()
    print(json.dumps(verify(args.root, json.loads(args.report.read_bytes())), sort_keys=True))
