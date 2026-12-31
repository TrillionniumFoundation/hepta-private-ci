"""Verify the feedback calculations via an explicit mixture of all segment signs."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from struct import unpack

from route_shift import (HERE, DEC, PI, UNIT, SOURCE, PHI0, add, cdf, contains, div,
                         exp_negative, loss, model, mul, number, require, root, square, sub)

V, ONE, ZERO = number(.6), number(1), number(0)


def fixed_obstruction(source):
    b = source['baseline_before']['contexts'][1]['parameters']
    tail = source['controls_before'][-1]['contexts'][1]['parameters']
    x, _, d, _, _, t = map(F, b)
    y, _, e, _, _, end = map(F, tail)
    require(t == end and 0 < d < e and y-x > F('.024') and y/x < F('1.05'), 'contexts')
    require(y+d*t < F('.69') and F('.65')**2 < F('.6')**2*t and t < F('1.1')**2, 'range')
    require(PI[1]*7 < 22*UNIT and F('.79')**2 < F(7, 11), 'pi')
    for r in (F('.65'), F('1.1')):
        require(F('.79')/r*(1-F('.69')**2/(2*r*r)) > F('.53'), 'density')
    a, b = map(F, source['point_target'])
    c, d = map(F, source['control_targets'][-1])
    M = a+F('1e-10')-F('.53')*F('.024')
    J = F('1.05')*(b+F('1e-10'))
    old = F(source['task_guard']['rows'][-1]['before_loss_interval'][1])
    lower = ((c-M)**2+(d-J)**2)/2
    require(c > M and d > J and lower > F('.00393329') > F('.00386229') > old,
            'strict conflict')
    return dict(proved=True, lower=str(lower), old_upper=str(old))


def law(context, a, matched=None, alpha=None):
    x0, _, _, sigma, h, T = map(number, context)
    reset = number(a)
    scale = square(sigma)
    require(5*h[1] < T[0] and 6*h[0] >= T[1], 'six terms')

    def tilt(distance):
        return exp_negative(div(mul(number(2), mul(V, distance)), scale))

    ex, ea = tilt(x0), tilt(reset)
    if alpha is None:
        w = div(add(ONE, div(number(matched), V)), number(2))
        k = mul(w, ex)
        alpha = div(k, add(sub(ONE, w), k))
    else:
        alpha = number(alpha)

    def signs(e):
        p = div(alpha, add(alpha, mul(e, sub(ONE, alpha))))
        # Equivalent likelihood ratios relative to +v for the two possible signs.
        return p, div(sub(ONE, p), e)

    sx, sa = signs(ex), signs(ea)
    values, held, derivatives = [ZERO]*2, [ZERO]*2, [ZERO]*2
    paths = 0
    for j in range(6):
        y = add(x0, mul(reset, number(j)))
        t = sub(T, mul(h, number(j)))
        d = mul(sigma, root(t))
        z = div(add(y, mul(V, t)), d)
        z2 = div(sub(mul(V, t), y), d)
        c = add(cdf(sub(ZERO, z)), mul(tilt(y), cdf(z2)))
        f = div(mul(mul(PHI0, y), exp_negative(div(square(z), number(2)))), mul(t, d))
        weight = ZERO
        for direction in product((0, 1), repeat=j+1):
            w = sx[direction[0]]
            for i in direction[1:]:
                w = mul(w, sa[i])
            weight = add(weight, w)
            paths += 1
        all_same = add(sx[0], div(sub(ONE, sx[0]), tilt(y)))
        dx = mul(sub(ONE, ex), add(*sx))
        da = mul(sub(ONE, ea), add(*sa))
        factor = add(dx, mul(number(j), da))
        for i, term in enumerate((c, f)):
            v = mul(weight, term)
            values[i] = add(values[i], v)
            held[i] = add(held[i], mul(all_same, term))
            derivatives[i] = sub(derivatives[i], mul(v, factor))
    require(paths == 126, 'directions')
    return dict(alpha=alpha, wx=sx[0], wa=sa[0], value=values, held=held,
                derivatives=derivatives)


def check_pair(record, values, key):
    for old, exact in zip(record, values):
        contains(old, exact, key)


def verify(doc, archive, source):
    require(doc['source'] == SOURCE and doc['protocol'] == 'd81a2e1c887c39bb70ffe2189027cf828d6f3b7f'
            and doc['schema'] == 'hepta.hcsn.feedback.v1' and int(doc['scale']) == DEC
            and doc['v'] == .6, 'header')
    old = [source['baseline_before']]+source['controls_before']
    targets = [source['point_target']]+source['control_targets']
    coeffs = unpack('<4d', bytes.fromhex(archive['methods'][0]['f64le']))
    dist, d0, slope, anchor = coeffs
    require([v['mode'] for v in doc['comparison']] == ['prior', 'shift'], 'contexts')
    for group in doc['comparison']:
        require(len(group['rows']) == 5 and group['negative_control'], 'groups')
        gates = {key: [] for key in ('constant', 'feedback', 'held')}
        for i, line in enumerate(group['rows']):
            p = old[i]['contexts'][1]['parameters']
            x0, a0, d, sigma, h, T = p
            require(p == archive['inputs'][i]['parameters'] and
                    line['input'] == old[i]['input'], 'inputs')
            a, mu = (a0, d) if group['mode'] == 'prior' else (dist, d0+slope*(d-anchor))
            require(a == line['dist'] and mu == line['m'] and abs(mu) < .6, 'match')
            result = law(p, a, matched=mu)
            for key in ('alpha', 'wx', 'wa'):
                contains(line[key], result[key], key)
            match = mul(V, sub(mul(number(2), result['wx']), ONE))
            require(match[0] <= number(mu)[0] <= match[1], 'drift')
            before = model(*map(number, p))
            constant = model(*map(number, (x0, a, mu, sigma, h, T)))
            data = dict(old=before, constant=constant, feedback=result['value'], held=result['held'])
            check_pair(line['derivative'], result['derivatives'], 'derivative')
            check_pair(line['change'], [sub(v, w) for v, w in zip(result['value'], constant)], 'change')
            require(line['held_higher'] and line['decreasing'] and
                    all(a[1] < b[0] for a, b in zip(result['value'], result['held'])) and
                    all(d[1] < 0 for d in result['derivatives']), 'ordering')
            for name, values in data.items():
                prediction = line[name]
                check_pair(prediction['value'], values, name)
                after = loss(values, targets[i])
                contains(prediction['loss'], after, 'loss')
                if i:
                    passed = after[1] < loss(before, targets[i])[0]
                else:
                    passed = all(max(map(abs, sub(z, number(y))))*10**10 <= UNIT
                                 for z, y in zip(values, targets[i]))
                require(prediction['pass'] == passed, 'gates')
                if name in gates:
                    gates[name].append(passed)
        require(group['summary'] == {k: dict(point=z[0], controls=sum(z[1:])) for k, z in gates.items()},
                'summary')

    root_info = doc['root']
    p = old[0]['contexts'][1]['parameters']
    tm, tj = map(number, targets[0])

    def query(alpha, expected):
        values = law(p, p[1], alpha=alpha)['value']
        check_pair(expected, values, 'root')
        return values

    u, v = [query(i, q) for i, q in enumerate(root_info['endpoints'])]
    require(root_info['possible'] and u[0][0] > tm[1] and v[0][1] < tm[0], 'range')
    require(0 < root_info['left'] < root_info['alpha'] < root_info['right'] < 1, 'alpha')
    L = query(root_info['left'], root_info['L'])
    R = query(root_info['right'], root_info['R'])
    point = query(root_info['alpha'], root_info['stored'])
    require(root_info['bracket'] and L[0][0] > tm[1] and R[0][1] < tm[0], 'bracket')
    require(root_info['excludes_current'] and L[1][1] < tj[0] and
            max(map(abs, sub(point[0], tm)))*10**10 <= UNIT, 'counterexample')
    return dict(verified=True, rows=10, terms_per_row=126, alpha_root_excludes_J=True,
                fixed_obstruction=fixed_obstruction(source))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', type=Path, default=HERE/'route_feedback.json')
    parser.add_argument('--source', type=Path,
                        default=HERE.parent/'window_task_edit_20261230_r3/RESULTS.json')
    args = parser.parse_args()
    old = args.source.read_bytes()
    archive = (HERE/'route_shift.json').read_bytes()
    require(sha256(old).hexdigest() == SOURCE and sha256(archive).hexdigest() ==
            '48f5f745307d1a72aa17c090e4ac7c7c8c35b058ed67b905a02e71a1988a6bdf', 'archive')
    print(json.dumps(verify(json.loads(args.check.read_text(encoding='utf-8-sig')),
                            json.loads(archive), json.loads(old))))
