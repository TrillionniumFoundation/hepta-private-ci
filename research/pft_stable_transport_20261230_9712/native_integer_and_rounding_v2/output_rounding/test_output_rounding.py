"""Independent integer-RNE and exact tiny-pipeline controls for the new bound."""
from fractions import Fraction as F
import json
import time
import output_rounding_bounds as sut

CASES, TRACES = [], []
COUNTS = dict(cases_attempted=0, cases_completed=0, cases_passed=0, cases_failed=0,
    scalar_R32_attempted=0, scalar_R32_completed=0, expected_overflows=0,
    pipeline_attempted=0, pipeline_completed=0, core_calls_attempted=0, core_calls_completed=0,
    RN64_attempted=0, RN64_completed=0, RN32_attempted=0, RN32_completed=0,
    real_NPZ_reads=0, model_forwards=0, actual_candidate_constructions=0)


def pow2(e): return F(1 << e) if e >= 0 else F(1, 1 << -e)
def sqsum(values): return sum((F(x) * F(x) for x in values), F(0))


def rne(value, precision, emin, emax):
    """Independent exact integer quantization, with ties to even and no FMA."""
    value = F(value); suffix = '64' if precision == 53 else '32'
    COUNTS['RN' + suffix + '_attempted'] += 1
    if not value:
        COUNTS['RN' + suffix + '_completed'] += 1
        return F(0)
    sign, magnitude = (-1 if value < 0 else 1), abs(value)
    exponent = magnitude.numerator.bit_length() - magnitude.denominator.bit_length()
    while pow2(exponent) > magnitude: exponent -= 1
    while pow2(exponent + 1) <= magnitude: exponent += 1
    quantum = pow2(max(emin - precision + 1, exponent - precision + 1))
    units = magnitude / quantum
    count, remainder = divmod(units.numerator, units.denominator)
    if 2 * remainder > units.denominator or (2 * remainder == units.denominator and count % 2): count += 1
    rounded = count * quantum
    maximum = (2 - pow2(1 - precision)) * pow2(emax)
    if rounded > maximum: raise OverflowError('finite RNE pipeline required')
    COUNTS['RN' + suffix + '_completed'] += 1
    return sign * rounded


def r64(x): return rne(x, 53, -1022, 1023)
def r32(x): return rne(x, 24, -126, 127)


def check_inverse(z, expected=None):
    COUNTS['scalar_R32_attempted'] += 1
    assert r64(z) == z
    s = r32(z)
    if expected is not None: assert s == expected
    epsilon, zeta = pow2(-24), pow2(-150)
    error = abs(s - z)
    bound = (epsilon * abs(s) + zeta) / (1 - epsilon)
    assert error <= bound
    assert (1 - epsilon) * error <= epsilon * abs(s) + zeta
    COUNTS['scalar_R32_completed'] += 1


def expect_overflow(function):
    try: function()
    except OverflowError:
        COUNTS['expected_overflows'] += 1
        return
    raise AssertionError('nonfinite point was accepted')


def normal_points():
    eps = pow2(-24)
    for sign in [1, -1]:
        check_inverse(sign * (1 + eps), F(sign))
        check_inverse(sign * (1 + 3 * eps), sign * (1 + pow2(-22)))


def subnormal_zero_points():
    check_inverse(F(0), F(0))
    for sign in [1, -1]:
        check_inverse(sign * pow2(-151), F(0))
        check_inverse(sign * pow2(-150), F(0))
        check_inverse(sign * 3 * pow2(-150), sign * pow2(-148))
        check_inverse(sign * (pow2(-126) - pow2(-150)), sign * pow2(-126))
        check_inverse(sign * (pow2(-126) + pow2(-150)), sign * pow2(-126))


def cancellation_point():
    left, right = pow2(20), -pow2(20) + 1 + pow2(-24)
    assert r64(left) == left and r64(right) == right
    check_inverse(r64(left + right), F(1))


def maximum_points():
    maximum = (2 - pow2(-23)) * pow2(127)
    threshold = maximum + pow2(103)
    for sign in [1, -1]:
        check_inverse(sign * maximum, sign * maximum)
        check_inverse(sign * (maximum + pow2(102)), sign * maximum)
        check_inverse(sign * (threshold - pow2(75)), sign * maximum)
        expect_overflow(lambda sign=sign: r32(sign * threshold))


def make_pipeline(a0, a1, v, w, B, b, u, kappa):
    COUNTS['pipeline_attempted'] += 1
    a0, a1, v, w, b, kappa = [list(map(F, row)) for row in [a0, a1, v, w, b, kappa]]
    B, u = [list(map(F, row)) for row in B], F(u)
    d, m = len(a0), len(w)
    for x in a0 + a1 + v + w + [u]: assert r64(x) == x
    for x in b + [x for row in B for x in row]: assert r32(x) == x
    ahat = [r64(a0[i] + r64(u * a1[i])) for i in range(d)]
    khat = [r64(x) for x in kappa]
    ideal = [[(a0[i] + u * a1[i]) * w[j] + v[i] * kappa[j] for i in range(d)] for j in range(m)]
    zB, newB = [], []
    for j in range(m):
        zrow, srow = [], []
        for i in range(d):
            p0, p1 = r64(ahat[i] * w[j]), r64(v[i] * khat[j])
            z = r64(B[j][i] + r64(p0 + p1))
            zrow.append(z); srow.append(r32(z))
        zB.append(zrow); newB.append(srow)
    reciprocal = r64(1 / u); gain = r64(reciprocal - 1)
    zH = [r64(b[j] + r64(gain * w[j])) for j in range(m)]
    newH = [r32(x) for x in zH]
    dh = [newH[j] - b[j] for j in range(m)]
    db = [[newB[j][i] - B[j][i] for i in range(d)] for j in range(m)]
    idealH = [(1 / u - 1) * x for x in w]
    norms = {'a0': sqsum(a0), 'a1': sqsum(a1), 'v': sqsum(v), 'w': sqsum(w),
             'parent_body': sqsum(x for row in B for x in row), 'parent_head': sqsum(b)}
    result = {'d': d, 'm': m, 'norms': norms, 'u': u, 'kappa': kappa,
        'U': sqsum(x for row in db for x in row) + sqsum(dh),
        'ideal_energy': sqsum(x for row in ideal for x in row) + sqsum(idealH),
        'stored_new': (newB, newH),
        'error32sq': sqsum(newB[j][i] - zB[j][i] for j in range(m) for i in range(d)) + sqsum(newH[j] - zH[j] for j in range(m)),
        'error64Bsq': sqsum(zB[j][i] - B[j][i] - ideal[j][i] for j in range(m) for i in range(d)),
        'error64Hsq': sqsum(zH[j] - b[j] - idealH[j] for j in range(m)),
        'total_errorsq': sqsum(db[j][i] - ideal[j][i] for j in range(m) for i in range(d)) + sqsum(dh[j] - idealH[j] for j in range(m))}
    COUNTS['pipeline_completed'] += 1
    return result


def call_core(d, m, norms, U, u, **kwargs):
    trace = {}; TRACES.append(trace); COUNTS['core_calls_attempted'] += 1
    result = sut.bound_output_rounding(d, m, norms, U, u, trace=trace, **kwargs)
    COUNTS['core_calls_completed'] += 1
    return result


def check_pipeline(p, L=None):
    kwargs = {} if L is None else {'ideal_lower': F(L), 'ideal_lower_scope': 'all_feasible_kappa'}
    result = call_core(p['d'], p['m'], p['norms'], p['U'], p['u'], **kwargs)
    errors, co = result['uniform_error'], result['coercivity']
    assert p['error32sq'] <= errors['final_conversion_joint_upper'] ** 2
    assert p['error64Bsq'] <= errors['preconversion_body_upper'] ** 2
    assert p['error64Hsq'] <= errors['preconversion_head_upper'] ** 2
    assert p['error64Bsq'] + p['error64Hsq'] <= errors['preconversion_joint_squared_upper']
    assert p['total_errorsq'] <= errors['joint_upper'] ** 2
    assert errors['joint_upper'] == errors['final_conversion_joint_upper'] + errors['preconversion_joint_upper']
    assert p['norms']['v'] * sqsum(p['kappa']) <= co['sublevel_V_times_kappa_norm_upper'] ** 2
    assert result['cutoff']['u_lower'] <= p['u']
    if p['norms']['v'] == 0:
        assert co['v_zero_branch'] is True and co['sublevel_V_times_kappa_norm_upper'] == 0
        assert co['sublevel_kappa_norm_upper'] is None and co['denominator_lower'] is None
    else:
        assert co['positive_denominator_verified'] is True and co['denominator_lower'] > 0
        assert sqsum(p['kappa']) <= co['sublevel_kappa_norm_upper'] ** 2
    if L is not None: assert 0 <= result['stored_family_energy_lower'] <= p['U']
    return result


def affine_identity():
    de, eta, r = pow2(-53), pow2(-1075), 1 + pow2(-53)
    Ea, A, W, V, Bb, sm, n, K = F(2, 7), F(3), F(5), F(7), F(11), F(3), F(6), F(13)
    Ek, M = de * K + eta * sm, A * W + V * K
    EP = Ea * W + V * Ek + de * ((A + Ea) * W + V * (K + Ek)) + 2 * eta * n
    ET = r * EP + de * M + eta * n
    ER = r * ET + de * (Bb + M) + eta * n
    p0 = r * Ea * W + de * A * W + r * V * eta * sm + 2 * eta * n
    t0 = r * p0 + de * A * W + eta * n
    beta = r * t0 + de * (Bb + A * W) + eta * n
    expanded = r ** 3 * Ea * W + (r ** 3 - 1) * A * W + r ** 3 * V * eta * sm + (2 * r ** 2 + r + 1) * eta * n + de * Bb
    rho = r ** 4 - 1
    assert beta == expanded and ER == beta + rho * V * K and 4 * de < rho < 5 * de


def swallowed_update():
    p = make_pipeline([0], [0], [1], [1], [[pow2(30)]], [0], 1, [1])
    assert p['U'] == 0 and p['ideal_energy'] == 1
    check_pipeline(p)


def matrix_pipeline():
    p = make_pipeline([F(1,2), -2], [F(3,4), F(1,2)], [1, F(3,2)], [F(5,4), F(-1,2)],
        [[F(7,4), pow2(-149)], [F(-3,2), pow2(-148)]], [F(7,8), F(-3,2)], F(3,4), [F(1,3), F(7,5)])
    check_pipeline(p)


def intermediate_independence():
    p = make_pipeline([-pow2(40)], [0], [1], [1], [[0]], [0], 1, [pow2(40)+1])
    q = make_pipeline([1], [0], [1], [1], [[0]], [0], 1, [0])
    a, b = check_pipeline(p), check_pipeline(q, F(1))
    assert p['U'] == q['U'] == 1
    assert a['final_conversion'] == b['final_conversion']
    assert a['preconversion_body_affine_error']['AW_upper'] > b['preconversion_body_affine_error']['AW_upper']


def zero_v_branch():
    args = ([1,1], [0,0], [0,0], [1], [[0,0]], [0], F(1))
    p = make_pipeline(*args, [0]); q = make_pipeline(*args, [pow2(1023)])
    assert p['stored_new'] == q['stored_new'] and p['U'] == q['U'] == 2
    result = check_pipeline(q, F(2))
    assert result['stored_family_energy_lower'] > 0


def tiny_v_branch():
    check_pipeline(make_pipeline([0], [0], [pow2(-1074)], [1], [[pow2(-149)]], [0], 1, [1]))


def max_pipeline_and_overflow():
    maximum = (2 - pow2(-23)) * pow2(127)
    p = make_pipeline([maximum + pow2(102)], [0], [0], [1], [[0]], [0], 1, [0])
    check_pipeline(p, (maximum + pow2(102)) ** 2)
    before = COUNTS['core_calls_attempted']
    expect_overflow(lambda: make_pipeline([pow2(128)], [0], [0], [1], [[0]], [0], 1, [0]))
    assert COUNTS['core_calls_attempted'] == before


def scope_and_budget_rejections():
    base = dict(a0=F(0), a1=F(0), v=F(0), w=F(1), parent_body=F(0), parent_head=F(0))
    trials = [(dict(base, w=F(0)), F(0), {}),
              (base, F(0), {'ideal_lower':F(1), 'ideal_lower_scope':'selector'}),
              (base, F(0), {'ideal_lower':F(1), 'ideal_lower_scope':'all_feasible_kappa'}),
              (dict(base, a0=F(1 << sut.MAX_BITS)), F(0), {})]
    for norms, U, kwargs in trials:
        try: call_core(1, 1, norms, U, F(1), **kwargs)
        except ValueError: pass
        else: raise AssertionError('invalid premise accepted')
        assert TRACES[-1]['status'] == 'failed' and 'work' in TRACES[-1]
        json.dumps(TRACES[-1])
    assert TRACES[-1]['work']['maximum_fraction_bits_observed'] > sut.MAX_BITS


def case(name, function):
    COUNTS['cases_attempted'] += 1
    try:
        function(); CASES.append({'name':name,'status':'passed'}); COUNTS['cases_passed'] += 1
    except BaseException as error:
        CASES.append({'name':name,'status':'failed','error_type':type(error).__name__,'error':str(error)}); COUNTS['cases_failed'] += 1
    COUNTS['cases_completed'] += 1


def main():
    start = time.monotonic()
    for name, fn in [('inverse_normal_ties_both_signs', normal_points),
        ('inverse_subnormal_zero_and_normal_boundary', subnormal_zero_points),
        ('inverse_after_large_cancellation', cancellation_point), ('inverse_maximum_finite_and_overflow_boundary', maximum_points),
        ('pre_F32_affine_coefficient_exact_identity', affine_identity), ('stored_zero_ideal_nonzero_pipeline', swallowed_update),
        ('nonorthogonal_matrix_nonbinary_kappa_pipeline', matrix_pipeline), ('final_conversion_independent_of_large_intermediate_norm', intermediate_independence),
        ('zero_v_supported_without_kappa_division', zero_v_branch), ('minimum_F64_nonzero_v', tiny_v_branch),
        ('maximum_finite_full_pipeline_and_reject_overflow', max_pipeline_and_overflow),
        ('scope_W_and_bit_cap_failure_trace', scope_and_budget_rejections)]:
        case(name, fn)
    result = {'schema':'hepta.storage-output-rounding.synthetic-controls.v2',
        'status':'passed' if COUNTS['cases_failed']==0 else 'failed','counts':COUNTS,'cases':CASES,'core_traces':TRACES,
        'inner_wall_seconds':time.monotonic()-start,'actual_instantiations':0,
        'scope':'new scalar inverse-R32 and complete tiny-pipeline controls; independent integer RNE; numeric signed zero only',
        'old_22_23_6_qualification_suites_rerun':False}
    print(json.dumps(result,sort_keys=True,indent=2))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
