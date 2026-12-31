"""Second proof using interval forward differentiation and an independent CDF."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack

from route_shift import (DEC, HERE, PHI0, SOURCE, UNIT, add, cdf, contains, div, exp_negative,
                         loss, model, mul, number, require, root, square, sub, up)
from route_feedback import ZERO, ONE, check_pair
from route_pair_field import PRIOR_EDIT, FEEDBACK_EDIT
from route_robust_field import Window, DUAL_EDIT

EPS = up(UNIT, 10**8)
ROUND = UNIT >> 50
A0, M0, SLOPE, DREF, XREF, Q, BA, BM = unpack('<8d', DUAL_EDIT)
NAMES = ['legacy', 'xonly', 'donly', 'both']


def wide(v, w=EPS):
    return v[0]-w, v[1]+w


def mag(x):
    return max(map(abs, x))


def negate(x):
    return sub(ZERO, x)


def norm(x):
    return x if isinstance(x, Jet) else Jet(number(x))


class Jet:
    """Interval value and its three first partials."""
    def __init__(self, value, gradient=(ZERO, ZERO, ZERO)):
        self.v = value
        self.g = tuple(gradient)

    def __add__(self, other):
        b = norm(other)
        return Jet(add(self.v, b.v), [add(x, y) for x, y in zip(self.g, b.g)])

    __radd__ = __add__

    def __neg__(self):
        return Jet(negate(self.v), map(negate, self.g))

    def __sub__(self, other):
        return self+(-norm(other))

    def __rsub__(self, other):
        return (-self)+other

    def __mul__(self, other):
        b = norm(other)
        return Jet(mul(self.v, b.v),
                   [add(mul(x, b.v), mul(self.v, y)) for x, y in zip(self.g, b.g)])

    __rmul__ = __mul__

    def __truediv__(self, other):
        b = norm(other)
        q = div(ONE, b.v)
        return self*Jet(q, [negate(mul(g, square(q))) for g in b.g])

    def __rtruediv__(self, other):
        return norm(other)/self

    def decay(self):
        z = exp_negative(self.v)
        return Jet(z, [negate(mul(x, z)) for x in self.g])

    def normal(self):
        density = mul(PHI0, exp_negative(div(square(self.v), number(2))))
        return Jet(cdf(self.v), [mul(x, density) for x in self.g])


def variable(v, axis):
    return Jet(v, [ONE if i == axis else ZERO for i in range(3)])


def forward(X, A, M):
    require(X[0] >= UNIT//4 and X[1] <= 5*UNIT//4 and UNIT//2 <= A[0] <= A[1] <= 5*UNIT//4
            and mag(M) < number(.6)[0], 'domain')
    x, a, m = [variable(q, i) for i, q in enumerate((X, A, M))]
    v, sigma, h, end = map(norm, (.6, .8, .2, 1.2))
    w = (1+m/v)/2

    def tilt(y):
        return (2*v*y/(sigma*sigma)).decay()

    k = w*tilt(x)
    alpha = k/(1-w+k)
    c = 1/(alpha+(1-alpha)*tilt(x))
    ca = 1/(alpha+(1-alpha)*tilt(a))
    count = rate = norm(0)
    for j in range(6):
        t, y = end-j*h, x+j*a
        r = sigma*Jet(root(t.v))
        z = (y+v*t)/r
        second = (v*t-y)/r
        count += c*((-z).normal()+tilt(y)*second.normal())
        rate += c*y*Jet(PHI0)*(z*z/2).decay()/(r*t)
        c *= ca
    return count, rate


def derivatives(record):
    jets = forward(*map(number, (XREF, A0, M0)))
    for r, line in zip(jets, record['J']):
        check_pair(line, r.g, 'derivatives')
    (mx, ma, mm), (jx, ja, jm) = [r.g for r in jets]
    det = sub(mul(ma, jm), mul(mm, ja))
    require(det[1] < 0, 'negative determinant')
    contains(record['det'], det, 'determinant')
    slopes = [div(sub(mul(mx, jm), mul(jx, mm)), negate(det)),
              div(sub(mul(ma, jx), mul(ja, mx)), negate(det))]
    check_pair(record['slopes'], slopes, 'slopes')
    for f, t in zip((BA, BM), slopes):
        require(mag(sub(number(f), t))*10**14 < UNIT, 'stored slopes')
    return jets


def box(x, d):
    X, D = wide(number(x)), wide(number(d))
    u, v = variable(X, 0)-XREF, variable(D, 1)-DREF
    q = norm(Q)
    r = u/(1+(u/q)*(u/q))
    t = v*v*v/(q*q+v*v)
    a, m = A0+BA*r, M0+BM*r+SLOPE*t
    result = forward(X, wide(a.v, ROUND), wide(m.v, ROUND))
    return result, a, m, X, D


def center(result, jets, target):
    values, a, m, _, _ = box(XREF, DREF)
    errors = []
    for j, f in enumerate(values):
        gx, ga, gm = f.g
        dx = add(gx, add(mul(ga, a.g[0]), mul(gm, m.g[0])))
        dd = mul(gm, m.g[1])
        base = mag(sub(jets[j].v, number(target[j])))
        errors.append(base+up(EPS*(mag(dx)+mag(dd))+ROUND*(mag(ga)+mag(gm)), UNIT))
        require(int(result['anchor'][j])*UNIT >= DEC*base, 'anchor')
        for key, value in (('dx', dx), ('dd', dd)):
            saved = result[key][j]
            require(int(saved[0])*UNIT <= DEC*value[1] and
                    int(saved[1])*UNIT >= DEC*value[0], 'overlap')
    passed = [10**10*v <= UNIT for v in errors]
    require(result['passed'] == passed and
            all(int(v) <= 10**8 for v in result['error']), 'box')
    return passed, [up(DEC*v, UNIT) for v in errors]


def control_box(row, target, saved):
    x, a, d, sigma, h, T = row
    values, _, _, X, D = box(x, d)
    reset, mu, s, ref = unpack('<4d', PRIOR_EDIT)
    affine = mul(number(s), sub(D, number(ref)))
    tail = list(map(number, (sigma, h, T)))
    old = model(X, number(a), D, *tail)
    shift = model(X, number(reset), wide(add(number(mu), affine), ROUND), *tail)
    pair = [z.v for z in forward(X, number(A0), wide(add(number(M0), affine), ROUND))]
    costs = [loss(v, target) for v in (old, shift, pair, [z.v for z in values])]
    for c, other in zip(costs, saved['loss']):
        require(int(other[0])*UNIT <= DEC*c[1] and int(other[1])*UNIT >= DEC*c[0],
                'control box overlap')
    wins = [costs[-1][1] < v[0] for v in costs[:3]]
    require(saved['wins'] == wins and saved['pass'] == all(wins[:2]), 'control wins')
    return wins, costs[-1][0] > costs[2][1]


def check_context(x, d, target, index, saved):
    model_field = Window(DUAL_EDIT, bool(index & 1), bool(index & 2))
    z = model_field.predict(x, d)
    require([saved[k] for k in ('x', 'd', 'a', 'm')] == [x, d, z['a'], z['mu']], 'write')
    check_pair(saved['value'], z['value'], 'value')
    cost = loss(z['value'], target)
    contains(saved['loss'], cost, 'point loss')
    errors = [mag(sub(v, number(t))) for v, t in zip(z['value'], target)]
    require(all(e*DEC <= int(s)*UNIT for e, s in zip(errors, saved['residuals'])), 'errors')
    require(saved['passed'] == [e*10**10 <= UNIT for e in errors], 'point gate')
    return cost


def verify(doc, raw):
    rows = [raw['baseline_before']]+raw['controls_before']
    targets = [raw['point_target']]+raw['control_targets']
    params = [r['contexts'][1]['parameters'] for r in rows]
    require(doc['schema'] == 'hepta.hcsn.feedback-robust.v1' and doc['source'] == SOURCE and
            doc['protocol'] == 'c05d62e444d330b4b966cc85e95240096a0b023a' and int(doc['scale']) == DEC, 'source')
    require(len(params) == len(targets) == 5 and len(doc['boxes']) == len(doc['tests']) == 4 and
            [t['name'] for t in doc['steps']] == NAMES, 'shape')
    require(DUAL_EDIT[:32] == FEEDBACK_EDIT and doc['solved']['field'] == DUAL_EDIT.hex() and
            doc['solved']['values'] == list(unpack('<8d', DUAL_EDIT)), 'field')
    require(params[0][0] == XREF and params[0][2] == DREF and Q == 1e-4 and
            all(p[3:] == [.8, .2, 1.2] for p in params), 'center')
    jets = derivatives(doc['solved'])
    passed, errors = center(doc['center'], jets, targets[0])
    e = 2**-27
    for i, sweep in enumerate(doc['steps']):
        require(len(sweep['points']) == 4, 'sweep')
        for k, point in enumerate(sweep['points']):
            check_context(XREF+e*(k & 1), DREF+e*(k >> 1), targets[0], i, point)
    boxes, losses = [], []
    for i, test in enumerate(doc['tests'], 1):
        p, target = params[i], targets[i]
        x, a, d, sigma, h, T = p
        require(test['u'] == rows[i]['input'] == doc['boxes'][i-1]['u'] and
                [c['name'] for c in test['cases']] == NAMES, 'row')
        now = [check_context(x, d, target, j, r) for j, r in enumerate(test['cases'])]
        reset, mu, s, ref = unpack('<4d', PRIOR_EDIT)
        old = loss(model(*map(number, p)), target)
        shift = loss(model(*map(number, (x, reset, mu+s*(d-ref), sigma, h, T))), target)
        refs = [old, shift, now[0]]
        check_pair(test['refLoss'], refs, 'refs')
        for v, r in zip(now, test['cases']):
            check_pair(r['deltas'], [sub(v, t) for t in refs], 'deltas')
            require(r['wins'] == [v[1] < t[0] for t in refs], 'point wins')
        wins, worse = control_box(p, target, doc['boxes'][i-1])
        boxes.append(all(wins[:2]))
        losses.append(worse)
    ok = all(passed) and all(boxes)
    require(doc['pass'] == ok and doc['reproduced'], 'decision')
    return dict(verified=True, local_pass=ok, anchor_box_upper_in_1e18=errors, pressure_cases=16,
                control_boxes_passed=sum(boxes), strictly_worse_than_pair=sum(losses))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', type=Path, default=HERE/'route_robust.json')
    parser.add_argument('--source', type=Path,
                        default=HERE.parent/'window_task_edit_20261230_r3/RESULTS.json')
    args = parser.parse_args()
    raw = args.source.read_bytes()
    require(sha256(raw).hexdigest() == SOURCE, 'source digest')
    data = json.loads(args.check.read_text(encoding='utf-8-sig'))
    require(sha256((json.dumps(data, ensure_ascii=False, separators=(',', ':'))+'\n').encode())
            .hexdigest() == '81c9234bc7f3aa1a7597d6a92ba2ff9862de023d3e2f07ad5970f74451bd3def', 'proof digest')
    print(json.dumps(verify(data, json.loads(raw))))
