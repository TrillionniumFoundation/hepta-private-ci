"""Uniform exact-rational bounds for the fixed rank-two storage pipeline.

The caller binds exact geometry, C/D, a proved ideal lower bound and an
admitted stored candidate. No file I/O, model calls or optimization.
"""
from fractions import Fraction as F
from math import isqrt

MAX_DIMENSION, MAX_CONSTRAINTS, MAX_BITS, SQRT_BITS = 768, 43, 16384, 128
DELTA, ETA = F(1, 1 << 53), F(1, 1 << 1075)
EPSILON, ZETA = F(1, 1 << 24), F(1, 1 << 150)
NORM_NAMES = {'a0', 'a1', 'v', 'w', 'parent_body', 'parent_head'}


class LimitError(ValueError):
    pass


class Arithmetic:
    def __init__(self, trace):
        self.work = trace['work'] = dict.fromkeys((
            'fraction_checks_attempted', 'fraction_checks_completed',
            'maximum_fraction_bits_observed', 'maximum_fraction_bits_accepted',
            'arithmetic_attempted', 'arithmetic_completed',
            'sqrt_attempted', 'sqrt_completed', 'sqrt_integer_bits_observed',
            'constraint_lines_validated', 'endpoint_line_evaluations_attempted',
            'endpoint_line_evaluations_completed', 'columns_completed'), 0)

    def check(self, value):
        self.work['fraction_checks_attempted'] += 1
        if type(value) is not F:
            raise ValueError('every numerical input must be an exact Fraction')
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.work['maximum_fraction_bits_observed'] = max(self.work['maximum_fraction_bits_observed'], bits)
        if bits > MAX_BITS:
            raise LimitError('canonical Fraction bit cap exceeded')
        self.work['maximum_fraction_bits_accepted'] = max(self.work['maximum_fraction_bits_accepted'], bits)
        self.work['fraction_checks_completed'] += 1
        return value

    def op(self, operation, x, y):
        self.work['arithmetic_attempted'] += 1
        if operation == 'add': value = x + y
        elif operation == 'sub': value = x - y
        elif operation == 'mul': value = x * y
        elif operation == 'div': value = x / y
        else: raise ValueError('unknown arithmetic operation')
        value = self.check(value)
        self.work['arithmetic_completed'] += 1
        return value

    def add(self, x, y): return self.op('add', x, y)
    def sub(self, x, y): return self.op('sub', x, y)
    def mul(self, x, y): return self.op('mul', x, y)
    def div(self, x, y): return self.op('div', x, y)

    def total(self, values):
        answer = F(0)
        for value in values:
            answer = self.add(answer, value)
        return answer

    def square(self, value):
        return self.mul(value, value)

    def sqrt_interval(self, value):
        self.work['sqrt_attempted'] += 1
        self.check(value)
        if value < 0:
            raise ValueError('nonnegative square-root argument required')
        shifted = value.numerator << (2 * SQRT_BITS)
        self.work['sqrt_integer_bits_observed'] = max(
            self.work['sqrt_integer_bits_observed'], shifted.bit_length(), value.denominator.bit_length())
        word = isqrt(shifted // value.denominator)
        lower = self.check(F(word, 1 << SQRT_BITS))
        upper = lower if self.square(lower) == value else self.check(F(word + 1, 1 << SQRT_BITS))
        if not 0 <= lower <= upper or self.square(lower) > value or self.square(upper) < value:
            raise ArithmeticError('outward square-root invariant failed')
        self.work['sqrt_completed'] += 1
        return lower, upper


def _sequence(value, maximum, name):
    if type(value) not in (tuple, list) or len(value) > maximum:
        raise LimitError(name + ' exceeds sequence cap')
    return value


def _calculate(d, m, squared_norms, C, D, ideal_lower, candidate_energy, candidate_u, trace):
    a = Arithmetic(trace)
    if type(d) is not int or type(m) is not int or not 1 <= m <= d <= MAX_DIMENSION:
        raise ValueError('dimensions must satisfy integer 1 <= m <= d <= 768')
    if type(squared_norms) is not dict or set(squared_norms) != NORM_NAMES:
        raise ValueError('complete six-norm geometry required')
    norms = {}
    for name in sorted(NORM_NAMES):
        value = a.check(squared_norms[name])
        if value < 0:
            raise ValueError('squared norm is negative')
        norms[name] = a.sqrt_interval(value)
    if squared_norms['w'] <= 0:
        raise ValueError('nonzero physical head direction required')
    L, U, uc = a.check(ideal_lower), a.check(candidate_energy), a.check(candidate_u)
    if L < 0 or U < 0 or not 0 < uc <= 1:
        raise ValueError('nonnegative energies and positive candidate domain required')
    _sequence(C, MAX_CONSTRAINTS, 'C rows')
    _sequence(D, MAX_CONSTRAINTS, 'D rows')
    if len(C) != len(D):
        raise ValueError('C/D row counts differ')
    for c_row, d_row in zip(C, D):
        _sequence(c_row, MAX_DIMENSION, 'C columns')
        _sequence(d_row, MAX_DIMENSION, 'D columns')
        if len(c_row) != m or len(d_row) != m:
            raise ValueError('C/D selected-column count mismatch')
        for c, q in zip(c_row, d_row):
            a.check(c); a.check(q)
            a.work['constraint_lines_validated'] += 1
    one, two = F(1), F(2)
    sd, sm, sdm = (a.sqrt_interval(F(x))[1] for x in (d, m, d * m))
    R = a.sqrt_interval(U)[1]
    WL, W = norms['w']
    A0, A1, V = (norms[k][1] for k in ('a0', 'a1', 'v'))
    Bb, Bh = norms['parent_body'][1], norms['parent_head'][1]
    omd, ome = a.sub(one, DELTA), a.sub(one, EPSILON)
    opd, ope = a.add(one, DELTA), a.add(one, EPSILON)
    twomd, twopd = a.sub(two, DELTA), a.add(two, DELTA)
    delta2 = a.add(a.mul(two, DELTA), a.square(DELTA))
    Ah = a.mul(ome, a.square(omd))
    G0 = a.add(omd, a.mul(twomd, ETA))
    P_lower = a.mul(a.mul(Ah, a.square(omd)), WL)
    Q_upper = a.total((a.mul(a.mul(Ah, G0), W),
        a.mul(a.add(a.mul(ome, DELTA), EPSILON), Bh),
        a.mul(a.add(a.mul(a.mul(ome, twomd), ETA), ZETA), sm)))
    if P_lower <= 0:
        raise LimitError('fixed sqrt precision did not establish a positive cutoff numerator')
    u0 = min(one, a.div(P_lower, a.add(R, Q_upper)))
    if not 0 < u0 <= uc <= 1:
        raise ValueError('admitted candidate does not satisfy the derived cutoff')
    S = a.div(one, u0)
    endpoint_norm_sq = F(0)
    endpoint_max = []
    for j in range(m):
        values = []
        for point in (u0, one):
            maximum = F(0)
            for i in range(len(C)):
                a.work['endpoint_line_evaluations_attempted'] += 1
                value = a.sub(a.sub(F(6), C[i][j]), a.mul(point, D[i][j]))
                maximum = max(maximum, value)
                a.work['endpoint_line_evaluations_completed'] += 1
            values.append(maximum)
        k = max(values)
        endpoint_max.append(k)
        endpoint_norm_sq = a.add(endpoint_norm_sq, a.square(k))
        a.work['columns_completed'] += 1
    K = a.sqrt_interval(endpoint_norm_sq)[1]
    A = a.add(A0, A1)
    Ea = a.total((a.mul(DELTA, A0), a.mul(delta2, A1), a.mul(a.mul(twopd, ETA), sd)))
    Ek = a.add(a.mul(DELTA, K), a.mul(ETA, sm))
    M = a.add(a.mul(A, W), a.mul(V, K))
    EP = a.total((a.mul(Ea, W), a.mul(V, Ek),
        a.mul(DELTA, a.add(a.mul(a.add(A, Ea), W), a.mul(V, a.add(K, Ek)))),
        a.mul(a.mul(two, ETA), sdm)))
    ET = a.total((a.mul(opd, EP), a.mul(DELTA, M), a.mul(ETA, sdm)))
    ER = a.total((a.mul(opd, ET), a.mul(DELTA, a.add(Bb, M)), a.mul(ETA, sdm)))
    EB = a.total((a.mul(ope, ER), a.mul(EPSILON, a.add(Bb, M)), a.mul(ZETA, sdm)))
    Eg = a.add(a.mul(delta2, S), a.mul(twopd, ETA))
    Sm1 = a.sub(S, one)
    Et = a.total((a.mul(Eg, W), a.mul(DELTA, a.mul(a.add(Sm1, Eg), W)), a.mul(ETA, sm)))
    head_size = a.add(Bh, a.mul(Sm1, W))
    Er = a.total((a.mul(opd, Et), a.mul(DELTA, head_size), a.mul(ETA, sm)))
    EH = a.total((a.mul(ope, Er), a.mul(EPSILON, head_size), a.mul(ZETA, sm)))
    E_sq = a.add(a.square(EB), a.square(EH))
    E_upper = a.sqrt_interval(E_sq)[1]
    sqrt_L_lower = a.sqrt_interval(L)[0]
    stored_norm_lower = max(F(0), a.sub(sqrt_L_lower, E_upper))
    raw_lower = a.square(stored_norm_lower)
    if raw_lower > U:
        raise ValueError('uniform lower bound conflicts with admitted candidate energy')
    stored_energy_lower = min(U, raw_lower)
    gap_upper = a.sub(U, stored_energy_lower)
    return {
        'schema': 'hepta.fixed-rank2-storage.uniform-bound.v1',
        'dimensions': {'feature': d, 'selected': m, 'constraints': len(C)},
        'squared_norms': dict(squared_norms), 'norm_intervals': norms,
        'candidate_energy': U, 'candidate_u': uc, 'ideal_global_lower': L,
        'cutoff': {'P_lower': P_lower, 'Q_upper': Q_upper, 'candidate_norm_upper': R,
                   'u_lower': u0, 'reciprocal_upper': S, 'candidate_above_cutoff': True},
        'endpoint_kappa_squared_norm': endpoint_norm_sq,
        'uniform_constants': {'A': A, 'K_upper': K, 'M': M,
            'E_a': Ea, 'E_k': Ek, 'E_P': EP, 'E_T': ET, 'E_R': ER, 'E_body': EB,
            'E_g': Eg, 'E_t': Et, 'E_r': Er, 'E_head': EH,
            'joint_error_squared_upper': E_sq, 'joint_error_upper': E_upper},
        'unclipped_stored_energy_lower': raw_lower,
        'unclipped_lower_consistent_with_candidate': True,
        'stored_family_energy_lower': stored_energy_lower,
        'stored_family_energy_upper': U, 'candidate_suboptimality_upper': gap_upper,
        'sqrt_precision_bits': SQRT_BITS, 'coefficient_rounding_included': True,
        'subnormal_additive_errors_included': True, 'finite_pipeline_required': True,
        'requires_valid_ideal_global_lower_and_bound_geometry': True,
        'all_F32_parameter_optimality_claimed': False,
        'model_forwards': 0, 'candidate_constructions': 0, 'optimizer_calls': 0,
        'endpoint_maxima_private': tuple(endpoint_max), 'work': dict(a.work)
    }


def bound_family(d, m, squared_norms, C, D, ideal_lower, candidate_energy, candidate_u, *, trace=None):
    if trace is not None and (type(trace) is not dict or trace):
        raise ValueError('trace must be None or an empty ordinary dict')
    target = {} if trace is None else trace
    target.update(api='bound_family', status='running', completed=False)
    try:
        result = _calculate(d, m, squared_norms, C, D, ideal_lower, candidate_energy, candidate_u, target)
        target.update(status='completed', completed=True)
        return result
    except BaseException as error:
        target.update(status='failed', error_type=type(error).__name__, error=str(error))
        raise
