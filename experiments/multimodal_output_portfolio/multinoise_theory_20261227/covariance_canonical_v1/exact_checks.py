"""Exact rational checks of the covariance-only stencil and Cholesky pullback.

No learned model, original experiment, transcendental root, or GPU is called.
The finite checks supplement the mathematical proofs in THEORY_ZH.md.
"""
from fractions import Fraction as F
from hashlib import sha256
from math import isqrt
from pathlib import Path
import json


def transpose(a):
    return [list(c) for c in zip(*a)]


def mm(a, b):
    assert len(a[0]) == len(b)
    return [[sum((x*y for x, y in zip(row, col)), F(0))
             for col in zip(*b)] for row in a]


def add(a, b):
    return [[x+y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def scale(a, s):
    return [[s*x for x in row] for row in a]


def eye(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def inner(a, b):
    return sum((x*y for ar, br in zip(a, b) for x, y in zip(ar, br)), F(0))


def exact_sqrt(v):
    if v <= 0:
        raise ValueError('Positive definite profile required')
    n, d = isqrt(v.numerator), isqrt(v.denominator)
    if n*n != v.numerator or d*d != v.denominator:
        raise ValueError('This rational fixture has no rational square root')
    return F(n, d)


def chol(a):
    n = len(a)
    if a != transpose(a):
        raise ValueError('Symmetric covariance required')
    l = [[F(0) for _ in range(n)] for _ in range(n)]
    for i in range(n):
        for j in range(i+1):
            v = a[i][j]-sum((l[i][k]*l[j][k] for k in range(j)), F(0))
            l[i][j] = exact_sqrt(v) if i == j else v/l[j][j]
    return l


def inverse_lower(l):
    n = len(l)
    result = [[F(0) for _ in range(n)] for _ in range(n)]
    for j in range(n):
        for i in range(n):
            result[i][j] = (F(i == j)-sum((l[i][k]*result[k][j]
                              for k in range(i)), F(0)))/l[i][i]
    return result


def phi(a):
    return [[a[i][j] if i > j else a[i][i]/2 if i == j else F(0)
             for j in range(len(a))] for i in range(len(a))]


def jacobian(l, e):
    inv = inverse_lower(l)
    return mm(l, phi(mm(mm(inv, e), transpose(inv))))


def adjoint(l, g, sigma):
    inv = inverse_lower(l)
    b = phi(mm(transpose(l), g))
    s = scale(add(b, transpose(b)), F(1, 2))
    gc = mm(mm(transpose(inv), s), inv)
    return gc, scale(mm(gc, sigma), F(2))


def rotation(m, first, second):
    a = eye(m)
    a[first][first] = a[second][second] = F(3, 5)
    a[first][second], a[second][first] = F(-4, 5), F(4, 5)
    return a


def polynomial(x):
    return sum((v**4 for v in x), F(0))+x[0]+x[0]**3+(
        x[0]*x[1]**2 if len(x) > 1 else F(0))


def stencil(l, r):
    d = len(l)
    h, step = F(1, d*r*r), F(1, r)
    center = [F(i+1, 7)+h*F(1-i, 11) for i in range(d)]
    nodes, plus, minus = [], [], []
    for j in range(d):
        xp = tuple(center[i]+step*l[i][j] for i in range(d))
        xm = tuple(center[i]-step*l[i][j] for i in range(d))
        nodes.extend((xp, xm)); plus.append(polynomial(xp)); minus.append(polynomial(xm))
    return {'nodes': nodes, 'Q': sum(plus+minus, F(0))/(2*d),
            'z': tuple((p-m)/(2*step) for p, m in zip(plus, minus))}


def main():
    checks, fixtures = [], []
    def check(name, condition):
        if condition is not True:
            raise AssertionError(name)
        checks.append({'name': name, 'passed': True})
    for d, m in ((1, 2), (2, 2), (2, 3), (3, 3), (3, 4)):
        for v in range(2):
            l = [[F(2+i+v, 2) if i == j else F((i+1)*(j+1)+v, 7)
                  if i > j else F(0) for j in range(d)] for i in range(d)]
            sigma = [row+[F(0)]*(m-d) for row in l]
            o = mm(rotation(m, 0, 1), rotation(m, m-2, m-1))
            if m == 2:
                o = rotation(m, 0, 1)
            rotated = mm(sigma, o)
            c, cr = mm(sigma, transpose(sigma)), mm(rotated, transpose(rotated))
            tag = f'd{d}_m{m}_v{v}'
            check(tag+'/orthogonal', mm(o, transpose(o)) == eye(m))
            check(tag+'/same_covariance', c == cr)
            check(tag+'/unique_factor', chol(c) == chol(cr) == l)
            for r in (2, 4, 8):
                check(tag+f'/stencil_r{r}', stencil(chol(c), r) == stencil(chol(cr), r))
            g = [[F((i+2)*(j+3)-v, 13) for j in range(d)] for i in range(d)]
            gc, gs = adjoint(l, g, sigma)
            gcr, gsr = adjoint(chol(cr), g, rotated)
            check(tag+'/symmetric_covariance_adjoint', gc == transpose(gc))
            check(tag+'/equivariant_parameter_adjoint', gcr == gc and gsr == mm(gs, o))
            for t in range(3):
                h = [[F((i+1)*(j+2)-(t+1), 17+t) for j in range(m)] for i in range(d)]
                e = add(mm(h, transpose(sigma)), mm(sigma, transpose(h)))
                dl = jacobian(l, e)
                check(tag+f'/tangent{t}/factor_identity',
                      add(mm(dl, transpose(l)), mm(l, transpose(dl))) == e)
                check(tag+f'/tangent{t}/pullback_duality',
                      inner(g, dl) == inner(gc, e) == inner(gs, h))
            k = [[F(0) for _ in range(m)] for _ in range(m)]
            k[0][1], k[1][0] = F(2, 3), F(-2, 3)
            h = mm(sigma, k)
            check(tag+'/rotation_tangent_zero',
                  add(mm(h, transpose(sigma)), mm(sigma, transpose(h))) == scale(c, F(0))
                  and inner(gs, h) == 0)
            fixtures.append({'d': d, 'm': m, 'variant': v,
                             'factor': [[str(x) for x in row] for row in l]})
    raw = stencil(eye(2), 2)
    rotated_raw = stencil(rotation(2, 0, 1), 2)
    check('raw_factor_axis_counterexample', raw['Q'] != rotated_raw['Q'])
    for name, matrix in (('zero_scalar', [[F(0)]]),
                         ('rank_one', [[F(1), F(1)], [F(1), F(1)]]),
                         ('indefinite', [[F(1), F(2)], [F(2), F(1)]])):
        rejected = False
        try:
            chol(matrix)
        except ValueError:
            rejected = True
        check(name+'/positive_definite_profile_rejection', rejected)
    root = Path(__file__).resolve().parent
    pins = {name: {'bytes': len((root/name).read_bytes()),
                  'sha256': sha256((root/name).read_bytes()).hexdigest()}
            for name in ('THEORY_ZH.md', 'exact_checks.py')}
    result = {'schema': 'ndu.covariance-canonical.exact-rational.v1', 'passed': True,
              'checks': checks, 'checks_passed': len(checks), 'fixtures': fixtures,
              'stencil_step_choices': [2, 4, 8], 'fixture_count': len(fixtures),
              'raw_axis_counterexample': {'Q': str(raw['Q']), 'rotated_Q': str(rotated_raw['Q']),
                                         'difference': str(rotated_raw['Q']-raw['Q'])},
              'source_pins': pins, 'arithmetic': 'Python Fraction; every equality exact',
              'scientific_model_encoder_native_optimization_calls': 0,
              'transcendental_root_evaluations': 0, 'finite_checks_are_not_global_proof': True}
    target = root/'EXACT_CHECKS.json'
    with target.open('x') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2); stream.write('\n')
    print(json.dumps({'passed': True, 'checks': len(checks), 'fixtures': len(fixtures),
                      'result': str(target)}))


if __name__ == '__main__':
    main()
