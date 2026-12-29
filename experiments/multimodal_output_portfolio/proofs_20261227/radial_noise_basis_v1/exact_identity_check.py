"""Small exact algebra check for two local stencil counterexamples.

Only Fraction arithmetic in Q(sqrt(2)); no candidate, model, solver, native,
codec, target, saved scientific array, or floating transcendental is read/run.
The linear-cubic C0 special case below has kappa=0, so no root solver is used.
"""
from fractions import Fraction as F
from pathlib import Path
import json
import sys

H = F(1, 32)
M = 2
BETA = F(3, 32)
KAPPA = F(0)
NU = F(3, 16)
TAYLOR_DEGREE = 32


def q(a=0, b=0):
    return (F(a), F(b))


def add(x, y):
    return (x[0] + y[0], x[1] + y[1])


def neg(x):
    return (-x[0], -x[1])


def sub(x, y):
    return add(x, neg(y))


def mul(x, y):
    return (x[0] * y[0] + 2 * x[1] * y[1], x[0] * y[1] + x[1] * y[0])


def scale(a, x):
    return (a * x[0], a * x[1])


def power(x, n):
    result = q(1)
    for _ in range(n):
        result = mul(result, x)
    return result


def real(x):
    if x[1] != 0:
        raise ValueError('Expected exact rational member of Q(sqrt(2))')
    return x[0]


def frac(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}


def quadratic(x):
    return {'rational': frac(x[0]), 'sqrt2_coefficient': frac(x[1])}


def exp_positive_interval(a):
    if not F(0) <= a <= F(3):
        raise ValueError('Fixed exact Taylor domain [0,3]')
    term = total = F(1)
    for k in range(1, TAYLOR_DEGREE + 1):
        term = term * a / k
        total += term
    next_term = term * a / (TAYLOR_DEGREE + 1)
    tail = next_term / (1 - a / (TAYLOR_DEGREE + 2))
    return total, total + tail


def tanh_squared_interval(x):
    lo, hi = exp_positive_interval(2 * x)
    return ((lo - 1) / (lo + 1)) ** 2, ((hi - 1) / (hi + 1)) ** 2


def stencil(function, rotated):
    radius = F(1, 4)  # radius^2 = m*h, checked below.
    columns = ((q(0, F(1, 2)), q(0, F(1, 2))),
               (q(0, -F(1, 2)), q(0, F(1, 2)))) if rotated else (
                   (q(1), q(0)), (q(0), q(1)))
    pairs = []
    for col in columns:
        plus = tuple(scale(radius, x) for x in col)
        minus = tuple(neg(x) for x in plus)
        pairs.append((function(plus), function(minus)))
    total = q(0)
    for pair in pairs:
        total = add(total, add(*pair))
    mean = scale(F(1, 2 * M), total)
    z = tuple(scale(1 / (2 * radius), sub(a, b)) for a, b in pairs)
    norm2 = real(add(power(z[0], 2), power(z[1], 2)))
    return {'pairs': pairs, 'mean': real(mean), 'z': z, 'norm2': norm2}


def main():
    checks = []
    def check(name, condition):
        checks.append({'name': name, 'passed': bool(condition)})
        if not condition:
            raise AssertionError(name)
    quartic = lambda x: add(power(x[0], 4), power(x[1], 4))
    linear_cubic = lambda x: add(x[0], power(x[0], 3))
    check('radius_squared_equals_m_h', F(1, 4) ** 2 == M * H)
    check('exact_global_monotonic_CFL', 16 * NU ** 2 * M * H <= 27)
    cases = {}
    for name, fn in (('quartic', quartic), ('linear_cubic', linear_cubic)):
        cases[name] = (stencil(fn, False), stencil(fn, True))
    original, rotated = cases['quartic']
    check('quartic_original_mean_4h2', original['mean'] == 4 * H ** 2)
    check('quartic_rotated_mean_2h2', rotated['mean'] == 2 * H ** 2)
    check('quartic_original_zero_z', original['norm2'] == 0)
    check('quartic_rotated_zero_z', rotated['norm2'] == 0)
    denominator = 1 + BETA * H
    y0, y1 = original['mean'] / denominator, rotated['mean'] / denominator
    check('quartic_exact_original_C0', y0 == F(4, 1027))
    check('quartic_exact_rotated_C0', y1 == F(2, 1027))
    check('quartic_exact_implicit_difference', denominator * (y0 - y1) == 2 * H ** 2)
    original, rotated = cases['linear_cubic']
    check('linear_cubic_both_zero_mean', original['mean'] == rotated['mean'] == 0)
    check('linear_cubic_original_z', original['z'] == (q(F(17, 16)), q(0)))
    check('linear_cubic_rotated_z', rotated['z'] ==
          (q(0, F(33, 64)), q(0, -F(33, 64))))
    check('linear_cubic_original_radius', original['norm2'] == F(17, 16) ** 2)
    check('linear_cubic_rotated_radius', rotated['norm2'] == F(33, 32) ** 2)
    check('linear_cubic_radial_difference_h', F(17, 16) - F(33, 32) == H)
    multiplier = NU * H / denominator
    check('linear_cubic_C0_factor', multiplier == F(6, 1027))
    r0 = tanh_squared_interval(F(17, 16))
    r1 = tanh_squared_interval(F(33, 32))
    check('exact_Taylor_intervals_ordered', F(0) < r0[0] <= r0[1] < 1
          and F(0) < r1[0] <= r1[1] < 1)
    gap = (multiplier * (r0[0] - r1[1]), multiplier * (r0[1] - r1[0]))
    check('strict_rotated_C0_gain_exact_interval', 0 < gap[0] <= gap[1])
    serialized = {}
    for name, pair in cases.items():
        serialized[name] = []
        for row in pair:
            serialized[name].append({'mean': frac(row['mean']), 'z': [quadratic(x) for x in row['z']],
                'norm_squared': frac(row['norm2']),
                'children_plus_minus': [[quadratic(x) for x in p] for p in row['pairs']]})
    result = {'schema': 'ndu.radial-noise-basis.exact-identities.v1', 'passed': True,
        'scope': 'Two analytic local polynomial stencils, not saved Hepta/model qualification',
        'h': frac(H), 'm': M, 'beta': frac(BETA), 'kappa': frac(KAPPA), 'nu': frac(NU),
        'ell': frac(F(0)), 'Taylor_degree': TAYLOR_DEGREE, 'checks': checks,
        'cases': serialized,
        'quartic_C0_original': frac(y0), 'quartic_C0_rotated': frac(y1),
        'linear_cubic_risk_original_interval': [frac(v) for v in r0],
        'linear_cubic_risk_rotated_interval': [frac(v) for v in r1],
        'linear_cubic_C0_original_interval': [frac(-multiplier * r0[1]), frac(-multiplier * r0[0])],
        'linear_cubic_C0_rotated_interval': [frac(-multiplier * r1[1]), frac(-multiplier * r1[0])],
        'linear_cubic_rotated_minus_original_C0_interval': [frac(v) for v in gap],
        'new_candidate_model_native_solver_calls': 0,
        'existing_scientific_artifacts_or_private_data_read': 0,
        'floating_transcendental_calls': 0}
    raw = (json.dumps(result, sort_keys=True, indent=2) + '\n').encode()
    path = Path(sys.argv[1])
    with path.open('xb') as f:
        f.write(raw)
    print(json.dumps({'passed': True, 'exact_checks': len(checks), 'result_bytes': len(raw)}, sort_keys=True))


if __name__ == '__main__':
    main()
