"""Exact, bounded examples accompanying the coordinate-transport theorem."""
if not __debug__:
    raise RuntimeError('Assertions are required; optimized Python is unsupported.')

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time


def matrix(rows):
    return [[F(x) for x in row] for row in rows]


def transpose(a):
    return [list(row) for row in zip(*a)]


def multiply(a, b):
    assert len(a[0]) == len(b)
    return [[sum((x*y for x, y in zip(row, col)), F(0))
             for col in transpose(b)] for row in a]


def add(a, b):
    assert len(a) == len(b) and len(a[0]) == len(b[0])
    return [[x+y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def subtract(a, b):
    return add(a, [[-x for x in row] for row in b])


def identity(n):
    return matrix([[int(i == j) for j in range(n)] for i in range(n)])


def inverse(a):
    n = len(a)
    assert all(len(row) == n for row in a)
    rows = [row[:] + eye for row, eye in zip(a, identity(n))]
    for j in range(n):
        pivot = next(i for i in range(j, n) if rows[i][j])
        rows[j], rows[pivot] = rows[pivot], rows[j]
        scale = rows[j][j]
        rows[j] = [v/scale for v in rows[j]]
        for i in range(n):
            if i != j:
                factor = rows[i][j]
                rows[i] = [x-factor*y for x, y in zip(rows[i], rows[j])]
    answer = [row[n:] for row in rows]
    assert multiply(a, answer) == identity(n)
    return answer


def moments(x, y):
    return multiply(x, transpose(x)), multiply(y, transpose(x))


def fit(s, b, w0, p):
    return multiply(add(b, multiply(w0, p)), inverse(add(s, p)))


def objective(w, x, y, w0, p):
    residual = subtract(multiply(w, x), y)
    d = subtract(w, w0)
    penalty = multiply(multiply(d, p), transpose(d))
    return sum((v*v for row in residual for v in row), F(0)) + sum(
        (penalty[i][i] for i in range(len(penalty))), F(0))


started = time.process_time()
x = matrix([[1, 0, 1, -2], [0, 1, 1, 3], [1, 1, 1, 1]])
y = matrix([[1, 2, 3, -1], [3, -1, 1, 2]])
w0 = matrix([[1, -2, '1/3'], ['-1/2', 2, 0]])
p = matrix([[2, 0, 0], [0, 3, 0], [0, 0, 1]])
s, b = moments(x, y)
w = fit(s, b, w0, p)
probes = matrix([[1, 2, -5], [7, -1, 3], [1, 1, 1]])
transforms = {
    'identity': identity(3),
    'orthogonal_bias_preserving': matrix([[0, 1, 0], [-1, 0, 0], [0, 0, 1]]),
    'nonorthogonal_scale': matrix([[2, 0, 0], [0, 1, 0], [0, 0, 1]]),
    'affine_bias_preserving': matrix([[2, 1, '1/2'], [0, 1, '-1/4'], [0, 0, 1]])}
for t in transforms.values():
    ti = inverse(t)
    xp = multiply(t, x)
    sp, bp = moments(xp, y)
    assert sp == multiply(multiply(t, s), transpose(t))
    assert bp == multiply(b, transpose(t))
    pp = multiply(multiply(t, p), transpose(t))
    w0p = multiply(w0, ti)
    wp = fit(sp, bp, w0p, pp)
    assert wp == multiply(w, ti)
    assert multiply(wp, multiply(t, probes)) == multiply(w, probes)
    for trial in (w0, w, matrix([[2, 3, 4], [-3, 5, 7]])):
        assert objective(trial, x, y, w0, p) == objective(
            multiply(trial, ti), xp, y, w0p, pp)

canonical_s = [[F(0)]*3 for _ in range(3)]
canonical_b = [[F(0)]*3 for _ in range(2)]
for cols, t in [((0, 2), transforms['nonorthogonal_scale']),
                ((1, 3), transforms['affine_bias_preserving'])]:
    xc = [[row[j] for j in cols] for row in x]
    yc = [[row[j] for j in cols] for row in y]
    sl, bl = moments(multiply(inverse(t), xc), yc)
    canonical_s = add(canonical_s, multiply(multiply(t, sl), transpose(t)))
    canonical_b = add(canonical_b, multiply(bl, transpose(t)))
assert canonical_s == s and canonical_b == b
assert fit(canonical_s, canonical_b, w0, p) == w

i2 = identity(2)
s2, b2 = moments(i2, matrix([[1, 1]]))
zero = matrix([[0, 0]])
t2 = matrix([[2, 0], [0, 1]])
sx, bx = moments(multiply(t2, i2), matrix([[1, 1]]))
correct = fit(sx, bx, zero, multiply(t2, transpose(t2)))
wrong = fit(sx, bx, zero, i2)
assert correct == matrix([['1/4', '1/2']])
assert wrong == matrix([['2/5', '1/2']])
assert multiply(correct, t2) == matrix([['1/2', '1/2']])
assert multiply(wrong, t2) == matrix([['4/5', '1/2']])
assert fit(s2, b2, zero, add(i2, i2)) == matrix([['1/3', '1/3']])

wc = matrix([['1/3', '-2/7'], ['-1/5', '3/11']])
zc = matrix([[2], [-1]])
error = matrix([['1/1000'], ['-1/2000']])
zp = add(zc, error)
epsilon, q, scale = F(1, 1000), F(1, 2**25), 2**24
quantized = [[F(round(v*scale), scale) for v in row] for row in wc]
original_scores = multiply(wc, zc)
new_scores = multiply(quantized, zp)
bounds = [sum(map(abs, row))*epsilon + q*sum(abs(r[0]) for r in zp) for row in wc]
assert all(abs(new_scores[a][0]-original_scores[a][0]) <= bounds[a] for a in range(2))
assert original_scores[0][0]-original_scores[1][0] > sum(bounds)
assert new_scores[0][0] > new_scores[1][0]

result = {'schema':'hepta.coordinate-transport-exact-review.v1','status':'PASS',
          'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'transform_profiles':list(transforms),'complete_objective_checks':12,
          'different_cell_coordinate_merge':True,'wrong_isotropic_prior_counterexample':True,
          'duplicated_prior_counterexample':True,'approximate_quantized_margin_example':True,
          'cpu_seconds':time.process_time()-started,'training_steps':0,'native_calls':0,
          'production_api_changed':False,'future_domain_alignment_proved':False}
print(json.dumps(result, sort_keys=True, indent=2))
