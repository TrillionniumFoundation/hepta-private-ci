"""Fixed rational controls for the stated Circuit comparison-matrix proof."""
from fractions import Fraction as Q
import json


def matrix(rows):
    return [[Q(x) for x in row] for row in rows]


def identity(n):
    return [[Q(i == j) for j in range(n)] for i in range(n)]


def multiply(a, b):
    return [[sum((x * y for x, y in zip(row, col)), Q(0))
             for col in zip(*b)] for row in a]


def vector(a, x):
    return [sum((v * w for v, w in zip(row, x)), Q(0)) for row in a]


def subtract(a, b):
    return [[x - y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def inverse(a):
    n = len(a)
    t = [row[:] + unit for row, unit in zip(a, identity(n))]
    for j in range(n):
        pivot = next(i for i in range(j, n) if t[i][j])
        t[j], t[pivot] = t[pivot], t[j]
        p = t[j][j]
        t[j] = [x / p for x in t[j]]
        for i in range(n):
            if i != j:
                p = t[i][j]
                t[i] = [x - p * y for x, y in zip(t[i], t[j])]
    return [row[n:] for row in t]


def block(a, b, c, d):
    return [row[:] + [v] for row, v in zip(a, b)] + [c[:] + [d]]


def run():
    groups = []

    def record(name, checks, evidence):
        groups.append({"name": name, "checks": checks, "passed": all(checks.values()),
                       "evidence": evidence})

    a = matrix([['1/4', '1/8'], ['1/8', '1/4']])
    eye = identity(2)
    r = inverse(subtract(eye, a))
    expected = matrix([['48/35', '8/35'], ['8/35', '48/35']])
    w = vector(r, [Q(1), Q(1)])
    record('resolvent and weights', {
        'independent_exact_inverse': r == expected,
        'two_sided_inverse': multiply(subtract(eye, a), r) == eye and multiply(r, subtract(eye, a)) == eye,
        'positive_weight_equation': vector(a, w) == [x - 1 for x in w],
        'common_q': all(x <= Q(3, 8) * y for x, y in zip(vector(a, w), w)),
    }, {'R': r, 'w': w, 'q': Q(3, 8)})

    gamma = Q(4)
    ap = [row[:] for row in a]
    ap[0][1] += gamma
    denom = 1 - gamma * r[1][0]
    update = [[r[i][j] + gamma * r[i][0] * r[1][j] / denom for j in range(2)] for i in range(2)]
    rp = inverse(subtract(eye, ap))
    wp = vector(rp, [Q(1), Q(1)])
    record('rank-one inverse', {
        'rank_one_equals_independent_elimination': update == rp,
        'strict_positive_denominator': denom == Q(3, 35),
        'weighted_stability_despite_unweighted_failure': all(x < y for x, y in zip(vector(ap, wp), wp)) and sum(ap[0]) > 1,
    }, {'denominator': denom, 'R_new': rp, 'w_new': wp})

    critical = [row[:] for row in a]
    critical[0][1] += Q(35, 8)
    v = [Q(6), Q(1)]
    beyond = [row[:] for row in a]
    beyond[0][1] += Q(9, 2)
    record('critical feedback', {
        'exact_eigenvalue_one_witness': vector(critical, v) == v,
        'beyond_threshold_nondecaying_positive_witness': all(x >= y for x, y in zip(vector(beyond, v), v)),
        'critical_scalar': Q(35, 8) * r[1][0] == 1,
    }, {'critical_gamma': Q(35, 8), 'witness': v})

    b, c, diagonal = [Q(1, 8), Q(0)], [Q(0), Q(1, 8)], Q(1, 4)
    rb = vector(r, b)
    cr = [sum((c[k] * r[k][j] for k in range(2)), Q(0)) for j in range(2)]
    feedback = sum((x * y for x, y in zip(c, rb)), Q(0))
    sigma = 1 - diagonal - feedback
    closed = [[r[i][j] + rb[i] * cr[j] / sigma for j in range(2)] + [rb[i] / sigma] for i in range(2)]
    closed.append([x / sigma for x in cr] + [1 / sigma])
    m = block(a, b, c, diagonal)
    rm = inverse(subtract(identity(3), m))
    record('new-cell block inverse', {
        'feedback_exact': feedback == Q(1, 280),
        'positive_margin': sigma == Q(209, 280),
        'block_formula_equals_elimination': closed == rm,
        'inverse_nonnegative': all(x >= 0 for row in rm for x in row),
    }, {'feedback': feedback, 'sigma': sigma, 'inverse': rm})

    mc = block(a, b, c, 1 - feedback)
    vc = rb + [Q(1)]
    record('new-cell critical vector', {
        'exact_fixed_positive_vector': vector(mc, vc) == vc,
        'strictly_positive': all(x > 0 for x in vc),
    }, {'a_critical': 1 - feedback, 'witness': vc})

    q = Q(3, 4)
    oldw = [Q(1), Q(1)]
    lower = sum((x * y for x, y in zip(c, oldw)), Q(0)) / (q - diagonal)
    upper = min((q * oldw[i] - vector(a, oldw)[i]) / b[i] for i in range(2) if b[i] > 0)
    common = oldw + [Q(1)]
    record('local common-weight interval', {
        'interval_exact': (lower, upper) == (Q(1, 4), Q(3)),
        'chosen_weight_admitted': lower <= common[-1] <= upper,
        'full_three_rows_satisfy_same_q': all(x <= q * y for x, y in zip(vector(m, common), common)),
    }, {'interval': [lower, upper], 'chosen_weights': common, 'q': q})

    internal = matrix([['1/4', 0], [0, '1/4']])
    coupling = matrix([[0, '1/8'], ['1/8', 0]])
    rd = inverse(subtract(eye, internal))
    transfer = multiply(rd, coupling)
    reconstructed = multiply(inverse(subtract(eye, transfer)), rd)
    critical_transfer = multiply(rd, matrix([[0, '3/4'], ['3/4', 0]]))
    record('two-tissue feedback', {
        'factorization_recovers_full_resolvent': reconstructed == r,
        'transfer_exact': transfer == matrix([[0, '1/6'], ['1/6', 0]]),
        'internally_stable_tissues_can_close_critical_loop': vector(critical_transfer, [Q(1), Q(1)]) == [Q(1), Q(1)],
    }, {'transfer': transfer, 'critical_transfer': critical_transfer})

    disturbance = [Q(1, 100), Q(0)]
    old_error, new_error = vector(r, disturbance), vector(rp, disturbance)
    record('sharp disturbance amplification', {
        'old_linear_error_fixed_equation': [x + d for x, d in zip(vector(a, old_error), disturbance)] == old_error,
        'new_linear_error_fixed_equation': [x + d for x, d in zip(vector(ap, new_error), disturbance)] == new_error,
        'new_stable_edge_increases_both_errors': all(x > y for x, y in zip(new_error, old_error)),
    }, {'disturbance': disturbance, 'old_error': old_error, 'new_error': new_error})
    return {'schema': 'hepta.circuit-growth.exact-results.v1', 'accepted': all(g['passed'] for g in groups),
            'groups_passed': sum(g['passed'] for g in groups), 'groups_total': len(groups),
            'groups': groups, 'new_model_runs': 0, 'new_training': 0, 'native_calls': 0,
            'scope': 'finite exact algebra controls; conditional proofs are separate'}


if __name__ == '__main__':
    print(json.dumps(run(), default=str, indent=2))
