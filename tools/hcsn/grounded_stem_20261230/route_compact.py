"""Verify compact drift using 320-bit interval jets and exact support-edge probes."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack

from route_shift import (DEC, HERE, SOURCE, UNIT, add, contains, div, loss, model,
                         mul, number, require, square, sub, up)
from route_pair_field import PRIOR_EDIT, Window as Pair
from route_robust_field import DUAL_EDIT, Window as Rational
from route_robust import (A0, M0, SLOPE, XREF, DREF, Q, BA, BM, ROUND, EPS,
                          variable, forward, wide, mag)
from route_compact_field import OPERATOR, Window


def edge_checks(records):
    expected = [(s, z) for s in (-1, 1) for z in (1-2**-16, 1, 1+2**-16)]
    require(len(records) == len(expected), 'edge count')
    for rec, (s, fraction) in zip(records, expected):
        h = F(fraction)
        t, z = F(Q)*s*h, h*h
        drift = F(SLOPE)*t
        require(rec['sign'] == s and rec['z'] == fraction and rec['inside'] == (h < 1), 'edge')
        v, g = (drift*(1-(1-z)**2), F(SLOPE)*z*(6-5*z)) if h <= 1 else (drift, F(SLOPE))
        contains(rec['delta'], number(v-drift), 'edge value')
        contains(rec['slope'], number(g-F(SLOPE)), 'edge slope')


def center(p, target):
    x, _, d, _, _, _ = p
    require(x == XREF and d == DREF and EPS < number(Q)[0], 'center')
    X, D = wide(number(x)), wide(number(d))
    u, v = variable(X, 0)-XREF, variable(D, 1)-DREF
    r = u/(1+(u/Q)*(u/Q))
    z = (v/Q)*(v/Q)
    a, m = A0+BA*r, M0+BM*r+SLOPE*v*z*(2-z)
    jets = forward(X, wide(a.v, ROUND), wide(m.v, ROUND))
    base = Window().predict(x, d)['value']
    require(Window().rollback().predict(x, d) == Rational().predict(x, d), 'rollback')
    errors = []
    for y, g, t in zip(base, jets, target):
        gx, ga, gm = g.g
        dx = add(gx, add(mul(ga, a.g[0]), mul(gm, m.g[0])))
        dd = mul(gm, m.g[1])
        err = mag(sub(y, number(t)))+up(EPS*(mag(dx)+mag(dd))+ROUND*(mag(ga)+mag(gm)), UNIT)
        errors.append(up(err*DEC, UNIT))
    return errors


def join(a, b):
    return min(a[0], b[0]), max(a[1], b[1])


def control(p, target, saved):
    x, a, d, sigma, h, end = p
    X, D = wide(number(x)), wide(number(d))
    v = sub(D, number(DREF))
    require(v[1] <= -number(Q)[1] or v[0] >= number(Q)[1], 'external')
    new = Window()
    require(new.rollback().predict(x, d) == Rational().predict(x, d), 'rollback')
    si = new.predict(x, d)
    require(si == Rational(DUAL_EDIT, True, False).predict(x, d), 'outside equality')
    require(saved['nominal'] == [si['a'], si['mu']], 'field')
    pair = Pair().predict(x, d)
    exact = sub(loss(si['value'], target), loss(pair['value'], target))
    contains(saved['pointDelta'], exact, 'nominal delta')

    u, q = sub(X, number(XREF)), number(Q)
    r = div(u, add(number(1), square(div(u, q))))
    da = mul(number(BA), r)
    dm = mul(number(BM), r)
    A = wide(add(number(A0), da), ROUND)
    old = add(number(M0), mul(number(SLOPE), v))
    M = wide(add(old, dm), ROUND)
    old = wide(old, ROUND)

    # Integrate through the convex hull of the rounded endpoints at identical X,D.
    jets = forward(X, join(A, number(A0)), join(M, old))
    change = number(0)
    for y, t in zip(jets, target):
        direction = add(mul(y.g[1], wide(da, ROUND)), mul(y.g[2], wide(dm, 2*ROUND)))
        change = add(change, mul(direction, sub(y.v, number(t))))
    require(change[0] <= exact[0] and change[1] >= exact[1], 'path coverage')
    require(int(saved['sameInputDelta'][0])*UNIT <= change[1]*DEC and
            int(saved['sameInputDelta'][1])*UNIT >= change[0]*DEC, 'overlap')
    require(saved['strict'] == (change[1] < 0) and int(saved['sameInputDelta'][1]) < 0,
            'same input result')
    tail = list(map(number, (sigma, h, end)))
    reset, mu, s, ref = unpack('<4d', PRIOR_EDIT)
    original = loss(model(X, number(a), D, *tail), target)
    shifted_d = wide(add(number(mu), mul(number(s), sub(D, number(ref)))), ROUND)
    shifted = loss(model(X, number(reset), shifted_d, *tail), target)
    compact = loss([y.v for y in forward(X, A, M)], target)
    ok = compact[1] < min(original[0], shifted[0])
    require(ok == saved['pass'], 'original and shifted')
    return ok, up(change[1]*DEC, UNIT)


def verify(saved, doc):
    require(saved['schema'] == 'hepta.hcsn.compact-drift.v1' and
            saved['protocol'] == '8180af436724336a4e3561a940ff030883657031' and
            saved['operator'] == OPERATOR and saved['source'] == SOURCE and
            saved['field'] == DUAL_EDIT.hex() and int(saved['scale']) == DEC, 'header')
    rows = [doc['baseline_before']]+doc['controls_before']
    params = [r['contexts'][1]['parameters'] for r in rows]
    targets = [doc['point_target']]+doc['control_targets']
    require(len(params) == len(targets) == 5 and len(saved['boxes']) == 4 and
            all(p[3:] == [.8, .2, 1.2] for p in params), 'dimensions')
    edge_checks(saved['edges'])
    errors = center(params[0], targets[0])
    local = max(errors) <= DEC//10**10
    require(local == saved['base']['pass'] and
            max(map(int, saved['base']['error'])) <= DEC//10**10, 'center')
    changes, ok = [], local
    for r, p, t, rec in zip(rows[1:], params[1:], targets[1:], saved['boxes']):
        require(r['input'] == rec['u'], 'input')
        passed, change = control(p, t, rec)
        ok &= passed
        changes.append(change)
    dominates = all(t < 0 for t in changes)
    require(ok == saved['pass'] and dominates == saved['beatsPair'], 'gate')
    return dict(verified=True, local_pass=ok, center_upper_in_1e18=errors,
                same_input_delta_upper_in_1e18=changes, controls_beat_pair=dominates,
                edge_probes=6, rollback=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', type=Path, default=HERE/'route_compact.json')
    parser.add_argument('--source', type=Path,
                        default=HERE.parent/'window_task_edit_20261230_r3/RESULTS.json')
    args = parser.parse_args()
    raw = args.source.read_bytes()
    require(sha256(raw).hexdigest() == SOURCE, 'source digest')
    rec = json.loads(args.check.read_text(encoding='utf-8-sig'))
    print(json.dumps(verify(rec, json.loads(raw))))
