"""Small independent exact synthetic controls; no NumPy, files or real weights."""
import json
import time
from fractions import Fraction as F
import all_kappa_bounds as sut

CASES, TRACES = [], []
COUNTS = dict(cases_attempted=0, cases_completed=0, cases_passed=0, cases_failed=0, bound_calls_attempted=0,
              bound_calls_completed=0, synthetic_pipeline_points=0,
              rne64_attempted=0, rne64_completed=0,
              rne32_attempted=0, rne32_completed=0,
              real_NPZ_reads=0, model_forwards=0, actual_candidate_constructions=0)


def pow2(e):
    return F(1 << e) if e >= 0 else F(1, 1 << -e)


def exact_rne(x, precision, minimum_exponent, maximum_exponent):
    """Independent integer RNE, including subnormals; numeric signed zero only."""
    x = F(x)
    suffix = '64' if precision == 53 else '32'
    COUNTS['rne' + suffix + '_attempted'] += 1
    if not x:
        COUNTS['rne' + suffix + '_completed'] += 1
        return F(0)
    sign, mag = (-1 if x < 0 else 1), abs(x)
    exponent = mag.numerator.bit_length() - mag.denominator.bit_length()
    while pow2(exponent) > mag:
        exponent -= 1
    while pow2(exponent + 1) <= mag:
        exponent += 1
    quantum = pow2(max(minimum_exponent - precision + 1, exponent - precision + 1))
    scaled = mag / quantum
    integer, remainder = divmod(scaled.numerator, scaled.denominator)
    twice = 2 * remainder
    if twice > scaled.denominator or (twice == scaled.denominator and integer % 2):
        integer += 1
    value = integer * quantum
    maximum = (2 - pow2(1 - precision)) * pow2(maximum_exponent)
    if value > maximum:
        raise OverflowError('independent finite-pipeline oracle overflow')
    COUNTS['rne' + suffix + '_completed'] += 1
    return sign * value


def r64(x): return exact_rne(x, 53, -1022, 1023)
def r32(x): return exact_rne(x, 24, -126, 127)
def sqsum(xs): return sum((F(x) * F(x) for x in xs), F(0))


def geometry(a0, a1, v, w, body, head):
    return {'a0': sqsum(a0), 'a1': sqsum(a1), 'v': sqsum(v), 'w': sqsum(w),
            'parent_body': sqsum(x for row in body for x in row), 'parent_head': sqsum(head)}


def call(d, m, norms, U, u, **kwargs):
    trace = {}
    TRACES.append(trace)
    COUNTS['bound_calls_attempted'] += 1
    result = sut.bound_all_kappa(d, m, norms, F(U), F(u), trace=trace, **kwargs)
    COUNTS['bound_calls_completed'] += 1
    return result


def point(a0, a1, v, w, body, head, u, kappa, **kwargs):
    COUNTS['synthetic_pipeline_points'] += 1
    a0, a1, v, w, head, kappa = [list(map(F, xs)) for xs in (a0, a1, v, w, head, kappa)]
    body, u = [list(map(F, row)) for row in body], F(u)
    d, m = len(a0), len(w)
    for x in a0 + a1 + v + w + [u]:
        assert r64(x) == x
    for x in head + [x for row in body for x in row]:
        assert r32(x) == x
    ahat = [r64(a0[i] + r64(u * a1[i])) for i in range(d)]
    khat = [r64(x) for x in kappa]
    ideal = [[(a0[i] + u * a1[i]) * w[j] + v[i] * kappa[j] for i in range(d)] for j in range(m)]
    stored = []
    for j in range(m):
        row = []
        for i in range(d):
            first = r64(ahat[i] * w[j])
            second = r64(v[i] * khat[j])
            total = r64(first + second)
            final = r32(r64(body[j][i] + total))
            row.append(final - body[j][i])
        stored.append(row)
    reciprocal = r64(1 / u)
    gain = r64(reciprocal - 1)
    hstored = [r32(r64(head[j] + r64(gain * w[j]))) - head[j] for j in range(m)]
    hideal = [(1 / u - 1) * x for x in w]
    U = sqsum(x for row in stored for x in row) + sqsum(hstored)
    norms = geometry(a0, a1, v, w, body, head)
    result = call(d, m, norms, U, u, **kwargs)
    co, err = result['coercivity'], result['uniform_error']
    assert result['cutoff']['u_lower'] <= u
    assert norms['v'] * sqsum(kappa) <= co['sublevel_V_times_kappa_norm_upper'] ** 2
    assert sqsum(kappa) <= co['sublevel_kappa_norm_upper'] ** 2
    eb2 = sqsum(stored[j][i] - ideal[j][i] for j in range(m) for i in range(d))
    eh2 = sqsum(x - y for x, y in zip(hstored, hideal))
    assert eb2 <= err['body_upper'] ** 2 and eh2 <= err['head_upper'] ** 2
    assert eb2 + eh2 <= err['joint_squared_upper'] <= err['joint_upper'] ** 2
    assert co['denominator_lower'] > 0 and co['V_lower_minus_slope_upper'] > 0
    return result, U, sqsum(x for row in ideal for x in row) + sqsum(hideal)


def expect_error(fn, cls=ValueError):
    try:
        fn()
    except cls:
        return
    raise AssertionError('expected rejection absent')


def case(name, fn):
    COUNTS['cases_attempted'] += 1
    try:
        fn()
        CASES.append({'name': name, 'status': 'passed'})
        COUNTS['cases_passed'] += 1
    except BaseException as error:
        CASES.append({'name': name, 'status': 'failed', 'error_type': type(error).__name__, 'error': str(error)})
        COUNTS['cases_failed'] += 1
    COUNTS['cases_completed'] += 1


def sqrt_controls():
    trace = {}
    a = sut.Arithmetic(trace)
    for exponent in (-1074, -149, -128, 0, 127, 1023):
        exact = pow2(exponent)
        lo, hi = a.sqrt_interval(exact ** 2)
        assert lo <= exact <= hi and 0 < lo <= hi <= 2 * lo
        assert lo ** 2 <= exact ** 2 <= hi ** 2
    for q in [F(0), F(2), F(3), F(1, 10), F(3) * pow2(-2148)]:
        lo, hi = a.sqrt_interval(q)
        assert lo ** 2 <= q <= hi ** 2
        if q: assert 0 < lo <= hi <= 2 * lo
        else: assert lo == hi == 0
    assert trace['work']['sqrt_attempted'] == trace['work']['sqrt_completed'] == 11
    TRACES.append({'api': 'independent_sqrt_controls', 'status': 'completed', **trace})


def rne_controls():
    assert r32(F(1) + pow2(-24)) == 1
    assert r32(F(1) + 3 * pow2(-24)) == 1 + pow2(-22)
    assert r32(pow2(-150)) == 0 and r32(3 * pow2(-150)) == pow2(-148)
    assert r32(-3 * pow2(-150)) == -pow2(-148)
    assert r64(pow2(-1075)) == 0 and r64(3 * pow2(-1075)) == pow2(-1073)
    expect_error(lambda: r32(pow2(128)), OverflowError)
    expect_error(lambda: r64(pow2(1024)), OverflowError)


def coefficient_identity():
    r, t, de, ep, eta, ze = 1 + sut.DELTA, 1 + sut.EPSILON, sut.DELTA, sut.EPSILON, sut.ETA, sut.ZETA
    Ea, A, W, V, Bb, sd, sm, n, K = F(2, 7), F(3), F(5), F(7), F(11), F(2), F(3), F(6), F(13)
    Ek, M = de * K + eta * sm, A * W + V * K
    EP = Ea * W + V * Ek + de * ((A + Ea) * W + V * (K + Ek)) + 2 * eta * n
    ET = r * EP + de * M + eta * n
    ER = r * ET + de * (Bb + M) + eta * n
    EB = t * ER + ep * (Bb + M) + ze * n
    p0 = r * Ea * W + de * A * W + r * V * eta * sm + 2 * eta * n
    t0 = r * p0 + de * A * W + eta * n
    r0 = r * t0 + de * (Bb + A * W) + eta * n
    beta = t * r0 + ep * (Bb + A * W) + ze * n
    expanded = t * r ** 3 * Ea * W + (t * r ** 3 - 1) * A * W + t * r ** 3 * V * eta * sm + (t * (2 * r ** 2 + r + 1) * eta + ze) * n + (t * de + ep) * Bb
    rho = t * r ** 4 - 1
    assert expanded == beta and EB == beta + rho * V * K and 0 < rho < F(1, 2)


def cancellation():
    result, U, ideal = point([-7], [2], [1], [1], [[0]], [0], 1, [5])
    assert U == ideal == 0 and result['coercivity']['sublevel_kappa_norm_upper'] >= 5


def hidden_by_parent():
    result, U, ideal = point([0], [0], [1], [1], [[pow2(30)]], [0], 1, [1])
    assert U == 0 and ideal == 1
    assert result['coercivity']['sublevel_kappa_norm_upper'] >= 1
    assert result['uses_ideal_norm_le_sqrt_stored_energy'] is False


def matrix_point():
    point([F(1, 2), -2], [F(3, 4), F(1, 2)], [1, F(3, 2)], [F(5, 4), F(-1, 2)],
          [[F(7, 4), pow2(-149)], [F(-3, 2), pow2(-148)]], [F(7, 8), F(-3, 2)], F(3, 4), [F(1, 3), F(7, 5)])


def positive_lower():
    result, U, ideal = point([1, 1], [0, 0], [1, 0], [1], [[0, 0]], [0], 1, [0],
                            ideal_lower=F(2), ideal_lower_scope='all_feasible_kappa')
    assert U == ideal == 2 and 0 < result['stored_family_energy_lower'] <= U


def scope_counterexample():
    _, U, ideal = point([-1], [0], [1], [1], [[0]], [0], 1, [1])
    assert U == ideal == 0
    assert F(-1) ** 2 == 1


BASE = dict(a0=F(0), a1=F(0), v=F(1), w=F(1), parent_body=F(0), parent_head=F(0))


def reject_case(**kwargs):
    norms = dict(BASE)
    norms.update(kwargs.pop('norms', {}))
    expect_error(lambda: call(kwargs.pop('d', 1), kwargs.pop('m', 1), norms,
                              kwargs.pop('U', 1), kwargs.pop('u', 1), **kwargs))
    assert TRACES[-1]['status'] == 'failed' and 'work' in TRACES[-1]


def cap_failure():
    norms = dict(BASE, a0=F(1 << sut.MAX_BITS))
    expect_error(lambda: call(1, 1, norms, 1, 1), sut.LimitError)
    trace = TRACES[-1]
    assert trace['status'] == 'failed' and trace['work']['maximum_fraction_bits_observed'] > sut.MAX_BITS
    assert trace['work']['fraction_checks_attempted'] > trace['work']['fraction_checks_completed']
    json.dumps(trace)


def trace_reuse_rejected():
    trace = {'prior_receipt': 'preserve'}
    COUNTS['bound_calls_attempted'] += 1
    expect_error(lambda: sut.bound_all_kappa(1, 1, BASE, F(1), F(1), trace=trace))
    assert trace == {'prior_receipt': 'preserve'}
    TRACES.append({'api': 'bound_all_kappa', 'status': 'rejected_nonempty_trace',
                   'caller_trace_unchanged': True, 'no_new_work_trace_due_to_reuse': True})


def main():
    started = time.monotonic()
    case('independent_RNE_ties_subnormal_overflow', rne_controls)
    case('positive_sqrt_brackets_exact_power_and_nonsquare', sqrt_controls)
    case('affine_coefficient_and_expanded_beta_exact_identity', coefficient_identity)
    case('nonorthogonal_exact_cancellation', cancellation)
    case('stored_zero_does_not_bound_ideal_norm', hidden_by_parent)
    case('nonorthogonal_matrix_nonbinary_kappa_parent_distinction', matrix_point)
    case('minimum_F64_v_positive_denominator', lambda: point([0], [0], [pow2(-1074)], [1], [[pow2(-149)]], [0], 1, [1]))
    case('minimum_F64_w_positive_head_cutoff', lambda: point([0], [0], [1], [pow2(-1074)], [[0]], [0], F(1, 2), [1]))
    case('large_finite_v_small_kappa', lambda: point([0], [0], [pow2(1023)], [1], [[0]], [0], 1, [pow2(-1022)]))
    case('valid_all_kappa_positive_lower', positive_lower)
    case('selector_lower_cannot_extend_counterexample', scope_counterexample)
    case('reject_selector_scope', lambda: reject_case(ideal_lower=F(0), ideal_lower_scope='selector'))
    case('reject_scope_without_lower', lambda: reject_case(ideal_lower_scope='all_feasible_kappa'))
    case('reject_zero_v_explicit_scope', lambda: reject_case(norms={'v': F(0)}))
    case('reject_zero_w_explicit_scope', lambda: reject_case(norms={'w': F(0)}))
    case('reject_nonfraction_norm', lambda: reject_case(norms={'a0': 0}))
    case('reject_nonbinary64_candidate_u', lambda: reject_case(u=F(1, 3)))
    case('reject_negative_stored_energy', lambda: reject_case(U=-1))
    case('reject_inconsistent_ideal_lower', lambda: reject_case(U=0, ideal_lower=F(1), ideal_lower_scope='all_feasible_kappa'))
    case('reject_bad_dimension', lambda: reject_case(d=1, m=2))
    case('bit_cap_preserves_failure_trace', cap_failure)
    case('nonempty_trace_is_not_overwritten', trace_reuse_rejected)
    payload = {'schema': 'hepta.all-kappa-storage.synthetic-controls.v1',
               'status': 'passed' if all(x['status'] == 'passed' for x in CASES) else 'failed',
               'cases': CASES, 'counts': COUNTS, 'trace_records': TRACES,
               'inner_wall_seconds': time.monotonic() - started,
               'scope': 'Independent exact synthetic RNE and algebra controls; no actual bound instantiation.',
               'prior_smoke_calls_not_in_counts': 1,
               'new_qualification_attempt': 1}
    print(json.dumps(payload, sort_keys=True, indent=2))
    return 0 if payload['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
