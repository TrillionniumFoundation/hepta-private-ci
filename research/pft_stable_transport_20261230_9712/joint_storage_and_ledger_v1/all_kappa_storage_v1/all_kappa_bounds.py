"""Exact conditional bounds for arbitrary kappa in a stored-energy sublevel.

No arrays, file I/O, model calls, optimizer or candidate construction.
The six supplied squared norms are bound geometry premises, not validated files.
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
    if squared_norms['w'] <= 0 or squared_norms['v'] <= 0:
        raise ValueError('positive w and v norm required for head and kappa coercivity')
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
    A0, A1, V, W = (norms[k][1] for k in ['a0', 'a1', 'v', 'w'])
    VL, WL = norms['v'][0], norms['w'][0]
    Bb, Bh = norms['parent_body'][1], norms['parent_head'][1]
    A, R = a.add(A0, A1), a.sqrt_interval(U)[1]
    r, t = a.add(one, DELTA), a.add(one, EPSILON)
    omd, ome = a.sub(one, DELTA), a.sub(one, EPSILON)
    delta2 = a.add(a.mul(two, DELTA), a.sq(DELTA))
    Ah = a.mul(ome, a.sq(omd))
    G0 = a.add(omd, a.mul(a.sub(two, DELTA), ETA))
    P = a.mul(a.mul(Ah, a.sq(omd)), WL)
    Q = a.total((a.mul(a.mul(Ah, G0), W),
        a.mul(a.add(a.mul(ome, DELTA), EPSILON), Bh),
        a.mul(a.add(a.mul(a.mul(ome, a.sub(two, DELTA)), ETA), ZETA), sm)))
    if P <= 0:
        raise ArithmeticError('head cutoff numerator not positive')
    u0 = min(one, a.div(P, a.add(R, Q)))
    if not 0 < u0 <= uc <= 1:
        raise ValueError('admitted stored candidate conflicts with head cutoff')
    S = a.div(one, u0)
    AW = a.mul(A, W)
    Ea = a.total((a.mul(DELTA, A0), a.mul(delta2, A1), a.mul(a.mul(a.add(two, DELTA), ETA), sd)))
    P0 = a.total((a.mul(a.mul(r, Ea), W), a.mul(DELTA, AW),
        a.mul(a.mul(a.mul(r, V), ETA), sm), a.mul(a.mul(two, ETA), n)))
    T0 = a.total((a.mul(r, P0), a.mul(DELTA, AW), a.mul(ETA, n)))
    R0 = a.total((a.mul(r, T0), a.mul(DELTA, a.add(Bb, AW)), a.mul(ETA, n)))
    beta = a.total((a.mul(t, R0), a.mul(EPSILON, a.add(Bb, AW)), a.mul(ZETA, n)))
    rho = a.sub(a.mul(t, a.sq(a.sq(r))), one)
    if not 0 <= rho < F(1, 2):
        raise ArithmeticError('rounding slope coefficient not below one-half')
    one_minus_rho = a.sub(one, rho)
    denominator_lower = a.mul(one_minus_rho, VL)
    direct_interval_denominator = a.sub(VL, a.mul(rho, V))
    if denominator_lower <= 0 or direct_interval_denominator <= 0:
        raise ArithmeticError('positive kappa coercivity denominator not established')
    numerator = a.total((R, AW, beta))
    VK_upper = a.div(numerator, one_minus_rho)
    K_upper = a.div(numerator, denominator_lower)
    EB = a.add(beta, a.mul(rho, VK_upper))
    Eg = a.add(a.mul(delta2, S), a.mul(a.add(two, DELTA), ETA))
    Sm1 = a.sub(S, one)
    Et = a.total((a.mul(Eg, W), a.mul(DELTA, a.mul(a.add(Sm1, Eg), W)), a.mul(ETA, sm)))
    head_size = a.add(Bh, a.mul(Sm1, W))
    Er = a.total((a.mul(r, Et), a.mul(DELTA, head_size), a.mul(ETA, sm)))
    EH = a.total((a.mul(t, Er), a.mul(EPSILON, head_size), a.mul(ZETA, sm)))
    E_sq = a.add(a.sq(EB), a.sq(EH))
    E = a.sqrt_interval(E_sq)[1]
    result = {'schema': 'hepta.all-kappa-storage.sublevel-bound.v1',
        'dimensions': {'feature': d, 'selected': m}, 'squared_norms': dict(squared_norms), 'norm_intervals': norms,
        'candidate_stored_energy': U, 'candidate_u': uc,
        'cutoff': {'P_lower': P, 'Q_upper': Q, 'stored_norm_upper': R, 'u_lower': u0, 'reciprocal_upper': S},
        'body_affine_error': {'A_upper': A, 'AW_upper': AW, 'E_a_upper': Ea, 'P_constant_upper': P0,
            'T_constant_upper': T0, 'R_constant_upper': R0, 'beta_upper': beta, 'rho_exact': rho,
            'slope_upper': a.mul(rho, V), 'exact_slope_structure': 'rho * ||v||'},
        'coercivity': {'denominator_structure': '(1-rho) * ||v||', 'denominator_lower': denominator_lower,
            'V_lower_minus_slope_upper': direct_interval_denominator, 'positive_denominator_verified': True,
            'sublevel_V_times_kappa_norm_upper': VK_upper, 'sublevel_kappa_norm_upper': K_upper},
        'uniform_error': {'body_upper': EB, 'head_upper': EH, 'joint_squared_upper': E_sq, 'joint_upper': E},
        'ideal_lower_scope': ideal_lower_scope, 'ideal_global_lower': L, 'stored_family_energy_lower': None,
        'stored_family_energy_upper': U, 'candidate_suboptimality_upper': None,
        'requires_admitted_stored_candidate_and_bound_geometry': True,
        'requires_independently_valid_all_feasible_ideal_lower': L is not None,
        'uses_ideal_norm_le_sqrt_stored_energy': False, 'uses_floor_endpoint_bound': False,
        'assumes_orthogonality': False, 'includes_all_subnormal_additive_terms': True,
        'finite_RNE_pipeline_required': True, 'all_F32_parameter_optimality_claimed': False,
        'real_NPZ_reads': 0, 'model_forwards': 0, 'candidate_constructions': 0, 'optimizer_calls': 0}
    if L is not None:
        lower_norm = max(F(0), a.sub(a.sqrt_interval(L)[0], E))
        raw_lower = a.sq(lower_norm)
        if raw_lower > U:
            raise ValueError('all-feasible ideal lower/geometry conflicts with admitted stored candidate')
        result.update(unclipped_stored_energy_lower=raw_lower, stored_family_energy_lower=min(U, raw_lower),
                      candidate_suboptimality_upper=a.sub(U, min(U, raw_lower)))
    result['work'] = dict(a.work)
    return result


def bound_all_kappa(d, m, squared_norms, candidate_energy, candidate_u, *,
                    ideal_lower=None, ideal_lower_scope=None, trace=None):
    if trace is not None and (type(trace) is not dict or trace):
        raise ValueError('trace must be an empty ordinary dict')
    target = {} if trace is None else trace
    target.update(api='bound_all_kappa', status='running', completed=False)
    try:
        result = _calculate(d, m, squared_norms, candidate_energy, candidate_u, ideal_lower, ideal_lower_scope, target)
        target.update(status='completed', completed=True)
        return result
    except BaseException as error:
        target.update(status='failed', error_type=type(error).__name__, error=str(error))
        raise
