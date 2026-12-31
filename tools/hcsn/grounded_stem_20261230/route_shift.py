"""Recheck the stored fields using outward integer arithmetic, without root search."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
from struct import unpack

HERE = Path(__file__).resolve().parent
SOURCE = '32b171dc58d02588fa23ed5744d255e89e81572b074f21b2f2b6352a37f746f5'
UNIT, DEC = 2**320, 10**18


def require(ok, name):
    if not ok:
        raise ValueError(str(name))


def up(x, d):
    return -((-x)//d)


def number(x):
    v = Fraction(x)*UNIT
    return v.numerator//v.denominator, up(v.numerator, v.denominator)


def add(a, b):
    return a[0]+b[0], a[1]+b[1]


def sub(a, b):
    return a[0]-b[1], a[1]-b[0]


def mul(a, b):
    products = [x*y for x in a for y in b]
    return min(products)//UNIT, up(max(products), UNIT)


def div(a, b):
    require(b[0] > 0, 'division')
    return (min(x*UNIT//y for x in a for y in b),
            max(up(x*UNIT, y) for x in a for y in b))


def square(a):
    b = mul(a, a)
    return max(0, b[0]), b[1]


def root(a):
    return isqrt(a[0]*UNIT), isqrt(a[1]*UNIT)+1


def arctan(r):
    a = sum(Fraction((-1)**j, (2*j+1)*r**(2*j+1)) for j in range(84))
    return number(a)[0], number(a+Fraction(1, 169*r**169))[1]


PI = sub(mul(number(16), arctan(5)), mul(number(4), arctan(239)))
PHI0 = div(number(1), root(mul(number(2), PI)))


def exponential(y):
    # Positive series for exp(y/256), then reciprocal. Residual after degree 72
    # is bounded by twice the next term since every later ratio is below 1/2.
    require(0 <= y <= 256*UNIT, 'exp input')
    a = b = u = v = UNIT
    for j in range(1, 74):
        q = UNIT*256*j
        u, v = u*y//q, up(v*y, q)
        if j < 73:
            a, b = a+u, b+v
        else:
            b += 2*v
    z = div(number(1), (a, b))
    for _ in range(8):
        z = square(z)
    return z


def exp_negative(a):
    return exponential(a[1])[0], exponential(a[0])[1]


def normal_point(x):
    if x < 0:
        return sub(number(1), normal_point(-x))
    if x >= 10*UNIT:
        require(10*27**50 > 10**71, 'tail inequality')
        return UNIT-up(UNIT, 10**21), UNIT
    # Positive series for P(Z<=x)-1/2. Last omitted sum is below 2*t301.
    a = b = u = v = x
    for j in range(1, 302):
        d = (2*j+1)*UNIT*UNIT
        u, v = u*x*x//d, up(v*x*x, d)
        if j <= 300:
            a, b = a+u, b+v
        else:
            b += 2*v
    exponent = div(square((x, x)), number(2))
    return add(number(.5), mul(mul(PHI0, exp_negative(exponent)), (a, b)))


def cdf(z):
    return normal_point(z[0])[0], normal_point(z[1])[1]


def model(x, a, mu, sigma, h, horizon):
    m = j = number(0)
    require(5*h[1] < horizon[0] and 6*h[0] >= horizon[1], 'six terms')
    for i in range(6):
        t = sub(horizon, mul(number(i), h))
        y = add(x, mul(number(i), a))
        d = mul(sigma, root(t))
        p = div(add(y, mul(mu, t)), d)
        z = div(sub(mul(mu, t), y), d)
        c = div(mul(number(2), mul(mu, y)), square(sigma))
        m = add(m, add(cdf(sub(number(0), p)), mul(exp_negative(c), cdf(z))))
        density = mul(mul(y, PHI0), exp_negative(div(square(p), number(2))))
        j = add(j, div(density, mul(t, d)))
    return m, j


def contains(saved, exact, context):
    require(int(saved[0])*UNIT <= DEC*exact[0] <= DEC*exact[1] <= int(saved[1])*UNIT,
            (context, saved, exact))


def loss(values, target):
    squares = [square(sub(v, number(y))) for v, y in zip(values, target)]
    return div(add(*squares), number(2))


def verify(doc, original):
    require(doc['schema'] == 'hepta.hcsn.window-shift.v1' and
            doc['protocol'] == '0f0b5a9dc4b664a9bcfa4aab029242eaa12b6019' and
            int(doc['scale']) == DEC and doc['source_sha256'] == SOURCE, 'protocol')
    old = [original['baseline_before']]+original['controls_before']
    targets = [original['point_target']]+original['control_targets']
    require(len(doc['inputs']) == len(old) == len(targets) == 5, 'inputs')
    for source, record, target in zip(old, doc['inputs'], targets):
        upper = source['contexts'][1]
        require(record == dict(input=source['input'], parameters=upper['parameters'],
                               target=target, prediction=source['prediction']), 'source')
        require(upper['parameters'][2] == (upper['call']-upper['risk'])/2-.1, 'old drift')
    x, _, anchor, sigma, h, T = old[0]['contexts'][1]['parameters']
    tm, tj = map(number, targets[0])
    require(targets[0] == [.43, .16], 'targets')

    def at(a, mu):
        return model(*map(number, (x, a, mu, sigma, h, T)))

    proof = doc['proof']
    corner1, corner2 = at(1.25, 0)[0], at(.5, .6)[0]
    contains(proof['minimum_at_zero'], corner1, 'corner1')
    contains(proof['maximum_at_hi'], corner2, 'corner2')
    require(corner1[0] > tm[1] and corner2[1] < tm[0], 'inner roots')
    require([v['a'] for v in proof['ends']] == [.5, 1.25], 'ends')
    for i, rec in enumerate(proof['ends']):
        require(0 < rec['left'] < rec['right'] < .6, 'bracket')
        ml, jl = at(rec['a'], rec['left'])
        mr, jr = at(rec['a'], rec['right'])
        for label, val in zip(('ml', 'mr', 'jl', 'jr'), (ml, mr, jl, jr)):
            contains(rec[label], val, label)
        require(rec['ok'] and ml[0] > tm[1] and mr[1] < tm[0], 'inner')
        require((i == 0 and jr[0] > tj[1]) or (i == 1 and jl[1] < tj[0]), 'outer')
    require(proof['exists'], 'existence')

    methods = doc['methods']
    require([(v['slope'], v['stress']) for v in methods] ==
            [(s, stress) for s in (-8, 1, 0) for stress in (False, True)], 'methods')
    results = []
    for item in methods:
        a, d0, s, ref = unpack('<4d', bytes.fromhex(item['f64le']))
        require(ref == anchor and s == item['slope'] and a == doc['sol']['chosen']['a']
                and d0 == doc['sol']['chosen']['mu'], 'stored field')
        stress = item['stress']
        eps = Fraction(1, 10**8) if stress else 0
        pad = number(-eps)[0], number(eps)[1]
        ok = []
        require(len(item['rows']) == 5, 'row count')
        for i, (line, row) in enumerate(zip(item['rows'], doc['inputs'])):
            x0, a0, d, sn, wait, stop = row['parameters']
            require(line['index'] == i and line['input'] == row['input'], 'order')
            X, D = add(number(x0), pad), add(number(d), pad)
            mu = d0+s*(d-ref)
            require(line['stored'] == mu, 'stored drift')
            if stress:
                r = UNIT >> 48
                M = add(add(number(d0), mul(number(s), sub(D, number(ref)))), (-r, r))
            else:
                M = number(mu)
            require(X[0] >= UNIT//4 and X[1] <= 5*UNIT//4 and 0 <= M[0] <= M[1]
                    and 5*M[1] <= 3*UNIT and .5 <= a <= 1.25 and sn == .8 and wait == .2
                    and stop == 1.2 and line['inBox'], 'boundaries')
            contains(line['x'], X, 'distance')
            contains(line['drift'], M, 'drift')
            fixed = [number(t) for t in (sn, wait, stop)]
            base = model(X, number(a0), D, *fixed)
            pred = model(X, number(a), M, *fixed)
            for k, values in (('old', base), ('prediction', pred)):
                for col, z in enumerate(values):
                    contains(line[k][col], z, (i, k, col))
            before, after = loss(base, row['target']), loss(pred, row['target'])
            contains(line['before'], before, 'before')
            contains(line['after'], after, 'after')
            err = [max(map(abs, sub(val, number(target)))) for val, target in zip(pred, row['target'])]
            require(all(z*DEC <= int(b)*UNIT for z, b in zip(err, line['error_upper'])), 'error')
            gate = max(err)*10**10 <= UNIT if i == 0 else after[1] < before[0]
            require(line['ok'] == gate, 'gate')
            ok.append(gate)
        require(item['pass'] == all(ok) and item['controls'] == sum(ok[1:]), 'aggregates')
        results.append(all(ok))
    require(doc['primary'] == results[0], 'primary')
    # Concrete perturbation in the declared stress box, chosen after the panel.
    a, mu, _, _ = unpack('<4d', bytes.fromhex(methods[0]['f64le']))
    xp = x+2.**-27
    require(Fraction(xp)-Fraction(x) == Fraction(1, 2**27) < Fraction(1, 10**8), 'witness')
    m, j = model(*map(number, (xp, a, mu, sigma, h, T)))
    require((tm[0]-m[1])*10**10 > UNIT and (tj[0]-j[1])*10**10 > UNIT,
            'perturbed precision failure')
    return dict(verified=True, exists=True, primary=results[0], cases=results,
                stress_counterexample_x=xp, controls=methods[0]['controls'])


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', type=Path, default=HERE/'route_shift.json')
    cli.add_argument('--source', type=Path,
                     default=HERE.parent/'window_task_edit_20261230_r3/RESULTS.json')
    args = cli.parse_args()
    raw = args.source.read_bytes()
    require(sha256(raw).hexdigest() == SOURCE, 'source identity')
    print(json.dumps(verify(json.loads(args.check.read_text(encoding='utf-8-sig')), json.loads(raw))))
