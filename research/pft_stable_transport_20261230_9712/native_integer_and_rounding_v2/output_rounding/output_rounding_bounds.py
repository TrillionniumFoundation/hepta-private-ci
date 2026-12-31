"""Output-norm final-F32 error plus exact pre-F32 all-kappa sublevel bounds.

Pure Fraction reference; no I/O, array decoding, candidates or model calls.
Arithmetic/sqrt helper is inherited verbatim from the independently qualified V1.
"""
from fractions import Fraction as F
from math import isqrt

MAX_DIMENSION, MAX_BITS, SQRT_BITS = 768, 16384, 128
DELTA, ETA = F(1, 1 << 53), F(1, 1 << 1075)
EPSILON, ZETA = F(1, 1 << 24), F(1, 1 << 150)
NORM_NAMES = {'a0', 'a1', 'v', 'w', 'parent_body', 'parent_head'}


class LimitError(ValueError):
    pass


class Arithmetic:
    def __init__(self, trace):
        self.work = trace['work'] = dict.fromkeys((
            'fraction_checks_attempted', 'fraction_checks_completed', 'maximum_fraction_bits_observed',
            'maximum_fraction_bits_accepted', 'arithmetic_attempted', 'arithmetic_completed',
            'sqrt_attempted', 'sqrt_completed', 'sqrt_integer_bits_observed',
            'positive_norm_brackets_attempted', 'positive_norm_brackets_completed'), 0)

    def check(self, value):
        self.work['fraction_checks_attempted'] += 1
        if type(value) is not F:
            raise ValueError('exact Fraction required')
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.work['maximum_fraction_bits_observed'] = max(self.work['maximum_fraction_bits_observed'], bits)
        if bits > MAX_BITS:
            raise LimitError('canonical Fraction bit cap exceeded')
        self.work['maximum_fraction_bits_accepted'] = max(self.work['maximum_fraction_bits_accepted'], bits)
        self.work['fraction_checks_completed'] += 1
        return value

    def op(self, name, x, y):
        self.work['arithmetic_attempted'] += 1
        if name == 'add': value = x + y
        elif name == 'sub': value = x - y
        elif name == 'mul': value = x * y
        elif name == 'div': value = x / y
        else: raise ValueError('unknown arithmetic operation')
        value = self.check(value)
        self.work['arithmetic_completed'] += 1
        return value

    def add(self, x, y): return self.op('add', x, y)
    def sub(self, x, y): return self.op('sub', x, y)
    def mul(self, x, y): return self.op('mul', x, y)
    def div(self, x, y): return self.op('div', x, y)
    def sq(self, x): return self.mul(x, x)

    def total(self, values):
        result = F(0)
        for value in values:
            result = self.add(result, value)
        return result

    def sqrt_interval(self, q):
        self.work['sqrt_attempted'] += 1
        self.check(q)
        if q < 0:
            raise ValueError('nonnegative sqrt argument required')
        scaled = q.numerator << (2 * SQRT_BITS)
        self.work['sqrt_integer_bits_observed'] = max(self.work['sqrt_integer_bits_observed'], scaled.bit_length(), q.denominator.bit_length())
        n = isqrt(scaled // q.denominator)
        lo = self.check(F(n, 1 << SQRT_BITS))
        hi = lo if self.sq(lo) == q else self.check(F(n + 1, 1 << SQRT_BITS))
        if q > 0:
            self.work['positive_norm_brackets_attempted'] += 1
            exponent = q.numerator.bit_length() - q.denominator.bit_length()
            if exponent >= 0:
                if q.numerator < (q.denominator << exponent): exponent -= 1
            elif (q.numerator << -exponent) < q.denominator:
                exponent -= 1
            half = exponent // 2
            power = self.check(F(1 << half) if half >= 0 else F(1, 1 << -half))
            lo = max(lo, power)
            hi = min(hi, self.mul(F(2), power))
            if not 0 < lo <= hi <= self.mul(F(2), lo):
                raise ArithmeticError('positive norm bracket invariant failed')
            self.work['positive_norm_brackets_completed'] += 1
        if not 0 <= lo <= hi or self.sq(lo) > q or self.sq(hi) < q:
            raise ArithmeticError('outward sqrt invariant failed')
        self.work['sqrt_completed'] += 1
        return lo, hi


def is_binary64_fraction(value):
    n, d = abs(value.numerator), value.denominator
    if n == 0:
        return True
    if d & (d - 1):
        return False
    denominator_power = d.bit_length() - 1
    trailing = (n & -n).bit_length() - 1
    return n.bit_length() - trailing <= 53 and trailing - denominator_power >= -1074 and n.bit_length() - 1 - denominator_power <= 1023


def _calculate(d, m, squared_norms, U, uc, L, ideal_lower_scope, trace):
    a = Arithmetic(trace)
    if type(d) is not int or type(m) is not int or not 1 <= m <= d <= MAX_DIMENSION:
        raise ValueError('integer dimensions 1 <= m <= d <= 768 required')
    if type(squared_norms) is not dict or set(squared_norms) != NORM_NAMES:
        raise ValueError('six exact squared norms required')
    norms = {}
    for name in sorted(NORM_NAMES):
        q = a.check(squared_norms[name])
        if q < 0:
            raise ValueError('negative squared norm')
        norms[name] = a.sqrt_interval(q)
    if squared_norms['w'] <= 0:
        raise ValueError('positive w norm required for head cutoff')
    U, uc = a.check(U), a.check(uc)
    if U < 0 or not 0 < uc <= 1 or not is_binary64_fraction(uc):
        raise ValueError('nonnegative stored energy and actual positive binary64 u required')
    if L is None:
        if ideal_lower_scope is not None:
            raise ValueError('scope without an ideal lower bound')
    else:
        L = a.check(L)
        if L < 0 or ideal_lower_scope != 'all_feasible_kappa':
            raise ValueError('independent nonnegative all-feasible-kappa ideal lower bound required')
    one, two = F(1), F(2)
    sd, sm, n = (a.sqrt_interval(F(x))[1] for x in [d, m, d * m])
    nt = a.sqrt_interval(F(d * m + m))[1]
    A0, A1, V, W = (norms[k][1] for k in ['a0', 'a1', 'v', 'w'])
    VL, WL = norms['v'][0], norms['w'][0]
    Bb, Bh = norms['parent_body'][1], norms['parent_head'][1]
    parent_square = a.add(squared_norms['parent_body'], squared_norms['parent_head'])
    P, R = a.sqrt_interval(parent_square)[1], a.sqrt_interval(U)[1]
    A, r = a.add(A0, A1), a.add(one, DELTA)
    omd, ome = a.sub(one, DELTA), a.sub(one, EPSILON)
    delta2 = a.add(a.mul(two, DELTA), a.sq(DELTA))
    Ah = a.mul(ome, a.sq(omd))
    G0 = a.add(omd, a.mul(a.sub(two, DELTA), ETA))
    cutoff_P = a.mul(a.mul(Ah, a.sq(omd)), WL)
    cutoff_Q = a.total((a.mul(a.mul(Ah, G0), W),
        a.mul(a.add(a.mul(ome, DELTA), EPSILON), Bh),
        a.mul(a.add(a.mul(a.mul(ome, a.sub(two, DELTA)), ETA), ZETA), sm)))
    if cutoff_P <= 0:
        raise ArithmeticError('head cutoff numerator not positive')
    u0 = min(one, a.div(cutoff_P, a.add(R, cutoff_Q)))
    if not 0 < u0 <= uc <= 1:
        raise ValueError('admitted stored candidate conflicts with head cutoff')
    S = a.div(one, u0)
    E32 = a.div(a.add(a.mul(EPSILON, a.add(P, R)), a.mul(ZETA, nt)), ome)
    AW = a.mul(A, W)
    Ea = a.total((a.mul(DELTA, A0), a.mul(delta2, A1), a.mul(a.mul(a.add(two, DELTA), ETA), sd)))
    P0 = a.total((a.mul(a.mul(r, Ea), W), a.mul(DELTA, AW),
        a.mul(a.mul(a.mul(r, V), ETA), sm), a.mul(a.mul(two, ETA), n)))
    T0 = a.total((a.mul(r, P0), a.mul(DELTA, AW), a.mul(ETA, n)))
    beta64 = a.total((a.mul(r, T0), a.mul(DELTA, a.add(Bb, AW)), a.mul(ETA, n)))
    rho64 = a.sub(a.sq(a.sq(r)), one)
    if not 0 <= rho64 < F(1, 2):
        raise ArithmeticError('pre-conversion rounding slope not below one-half')
    one_minus_rho64 = a.sub(one, rho64)
    v_zero = squared_norms['v'] == 0
    if v_zero:
        Y, K, denominator_lower, direct_denominator = F(0), None, None, None
    else:
        denominator_lower = a.mul(one_minus_rho64, VL)
        direct_denominator = a.sub(VL, a.mul(rho64, V))
        if denominator_lower <= 0 or direct_denominator <= 0:
            raise ArithmeticError('positive kappa coercivity denominator not established')
        numerator = a.total((R, AW, E32, beta64))
        Y = a.div(numerator, one_minus_rho64)
        K = a.div(Y, VL)
    EB64 = a.add(beta64, a.mul(rho64, Y))
    Eg = a.add(a.mul(delta2, S), a.mul(a.add(two, DELTA), ETA))
    Sm1 = a.sub(S, one)
    Et = a.total((a.mul(Eg, W), a.mul(DELTA, a.mul(a.add(Sm1, Eg), W)), a.mul(ETA, sm)))
    head_size = a.add(Bh, a.mul(Sm1, W))
    EH64 = a.total((a.mul(r, Et), a.mul(DELTA, head_size), a.mul(ETA, sm)))
    pre64_square = a.add(a.sq(EB64), a.sq(EH64))
    pre64_upper = a.sqrt_interval(pre64_square)[1]
    E = a.add(E32, pre64_upper)
    result = {'schema': 'hepta.all-kappa-storage.output-rounding-bound.v2',
        'dimensions': {'feature': d, 'selected': m, 'final_conversion_components': d * m + m},
        'squared_norms': dict(squared_norms), 'norm_intervals': norms,
        'candidate_stored_energy': U, 'candidate_u': uc,
        'cutoff': {'P_lower': cutoff_P, 'Q_upper': cutoff_Q, 'stored_norm_upper': R,
                   'u_lower': u0, 'reciprocal_upper': S},
        'final_conversion': {'parent_joint_squared_norm': parent_square, 'parent_joint_norm_upper': P,
            'stored_update_norm_upper': R, 'component_sqrt_upper': nt,
            'denominator_exact': ome, 'joint_F32_error_upper': E32,
            'uses_final_stored_output_norm': True},
        'preconversion_body_affine_error': {'A_upper': A, 'AW_upper': AW, 'E_a_upper': Ea,
            'P_constant_upper': P0, 'T_constant_upper': T0, 'beta64_upper': beta64,
            'rho64_exact': rho64, 'slope_upper': a.mul(rho64, V)},
        'coercivity': {'v_zero_branch': v_zero, 'kappa_norm_bound_required': not v_zero,
            'denominator_structure': '(1-rho64) * ||v||', 'denominator_lower': denominator_lower,
            'V_lower_minus_slope_upper': direct_denominator,
            'positive_denominator_verified': None if v_zero else True,
            'sublevel_V_times_kappa_norm_upper': Y, 'sublevel_kappa_norm_upper': K},
        'uniform_error': {'final_conversion_joint_upper': E32, 'preconversion_body_upper': EB64,
            'preconversion_head_upper': EH64, 'preconversion_joint_squared_upper': pre64_square,
            'preconversion_joint_upper': pre64_upper, 'joint_upper': E},
        'ideal_lower_scope': ideal_lower_scope, 'ideal_global_lower': L,
        'stored_family_energy_lower': None, 'stored_family_energy_upper': U,
        'candidate_suboptimality_upper': None,
        'requires_admitted_stored_candidate_and_bound_geometry': True,
        'requires_independently_valid_all_feasible_ideal_lower': L is not None,
        'uses_ideal_norm_le_sqrt_stored_energy': False, 'uses_floor_endpoint_bound': False,
        'assumes_orthogonality': False, 'includes_all_subnormal_additive_terms': True,
        'final_F32_error_counted_once_in_joint_norm': True, 'finite_RNE_pipeline_required': True,
        'all_F32_parameter_optimality_claimed': False, 'model_forwards': 0, 'NPZ_reads': 0,
        'candidate_constructions': 0, 'optimizer_calls': 0}
    if L is not None:
        lower_norm = max(F(0), a.sub(a.sqrt_interval(L)[0], E))
        lower = a.sq(lower_norm)
        if lower > U:
            raise ValueError('all-feasible ideal lower/geometry conflicts with admitted stored candidate')
        result.update(stored_family_energy_lower=lower, candidate_suboptimality_upper=a.sub(U, lower))
    result['work'] = dict(a.work)
    return result


def bound_output_rounding(d, m, squared_norms, candidate_energy, candidate_u, *,
                          ideal_lower=None, ideal_lower_scope=None, trace=None):
    if trace is not None and (type(trace) is not dict or trace):
        raise ValueError('trace must be an empty ordinary dict')
    target = {} if trace is None else trace
    target.update(api='bound_output_rounding', status='running', completed=False)
    try:
        result = _calculate(d, m, squared_norms, candidate_energy, candidate_u, ideal_lower, ideal_lower_scope, target)
        target.update(status='completed', completed=True)
        return result
    except BaseException as error:
        target.update(status='failed', error_type=type(error).__name__, error=str(error))
        raise
