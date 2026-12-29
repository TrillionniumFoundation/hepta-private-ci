"""Probability-constrained finite moment-NDU with exact support decisions.

All mathematical inputs are integers or Fractions. Square roots return rational
outer bounds using integer isqrt. No learned model, native or codec imports.
"""
from fractions import Fraction as F
from math import isqrt

MAX_STATES = 16
MAX_BITS = 8192
MAX_COUNT = (1 << 64) - 1


def rational(x):
    if type(x) is int:
        x = F(x)
    if type(x) is not F:
        raise TypeError('Exact integer or Fraction; bool and float excluded')
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_BITS:
        raise ValueError('Bounded rational input required')
    return x


def probabilities(counts):
    if type(counts) not in (list, tuple) or not 1 <= len(counts) <= MAX_STATES:
        raise ValueError('Complete finite count vector')
    if any(type(c) is not int or not 0 <= c <= MAX_COUNT for c in counts):
        raise ValueError('Unsigned bounded counts; bool excluded')
    n = sum(counts)
    if n <= 0:
        raise ValueError('Positive total mass')
    return tuple(F(c, n) for c in counts)


def sqrt_interval(x, bits=96):
    x = rational(x)
    if x < 0 or type(bits) is not int or not 8 <= bits <= 256:
        raise ValueError('Nonnegative argument and bounded precision')
    a, b = x.numerator, x.denominator
    na, nb = isqrt(a), isqrt(b)
    if na * na == a and nb * nb == b:
        y = F(na, nb)
        return y, y
    scale = 1 << bits
    n = isqrt((a * scale * scale) // b)
    lo, hi = F(n, scale), F(n + 1, scale)
    assert lo * lo <= x <= hi * hi
    return lo, hi


def dyadic_interval(lo, hi, bits=96):
    lo, hi = rational(lo), rational(hi)
    if lo > hi or type(bits) is not int or not 8 <= bits <= 256:
        raise ValueError('Ordered interval and bounded precision')
    scale = 1 << bits
    lower = (lo.numerator * scale) // lo.denominator
    upper = -((-hi.numerator * scale) // hi.denominator)
    return F(lower, scale), F(upper, scale)


def affine_sqrt_interval(a, b, x, bits=96):
    a, b = rational(a), rational(b)
    lo, hi = sqrt_interval(x, bits)
    if b < 0:
        lo, hi = hi, lo
    return a + b * lo, a + b * hi


def old_box_monotone(counts, h, beta, span):
    """Necessary and sufficient for the old smooth formula on this whole box."""
    p = probabilities(counts)
    h, beta, span = map(rational, (h, beta, span))
    if h <= 0 or beta < 0 or span < 0:
        raise ValueError('h positive, beta and span nonnegative')
    return all(beta * beta * (1-x)**2 * span**2 <=
               1 + x * (1-x) * span**2 / h for x in p if 0 < x < 1)


def active_solution(values, counts, h, beta):
    """Exact KKT candidate; sqrt coefficients encode the unique minimizer."""
    p = probabilities(counts)
    if type(values) not in (list, tuple) or len(values) != len(p):
        raise ValueError('Values match the complete ordered count vector')
    v = tuple(rational(x) for x in values)
    h, beta = rational(h), rational(beta)
    if h <= 0 or beta < 0:
        raise ValueError('h positive and beta nonnegative')
    support = sorted((i for i, x in enumerate(p) if x > 0), key=lambda i: (v[i], i))
    mean = sum((p[i] * v[i] for i in support), F(0))
    if beta == 0:
        return {'kind': 'mean', 'active': support, 'p': p, 'values': v,
                'h': h, 'beta': beta, 'value_c': mean, 'value_rad': F(0),
                't2': F(0), 'chi_squared': F(0),
                'q_forms': tuple((x, F(0)) for x in p), 'kkt_checks': []}
    for count in range(1, len(support) + 1):
        active, outside = support[:count], support[count:]
        mass = sum((p[i] for i in active), F(0))
        mu = sum((p[i] * v[i] for i in active), F(0)) / mass
        var = sum((p[i] * (v[i] - mu)**2 for i in active), F(0))
        d0 = 1 / mass - 1
        a = beta * beta * h - d0
        if a <= 0:
            continue
        t2 = a / (h + var)
        threshold2 = 1 / (mass * mass)
        checks, good = [], True
        for i in active:
            delta = v[i] - mu
            ok = delta <= 0 or t2 * delta * delta < threshold2
            checks.append({'i': i, 'active': True, 'delta': delta,
                           'square': t2 * delta * delta, 'threshold2': threshold2,
                           'passed': ok})
            good = good and ok
        for i in outside:
            delta = v[i] - mu
            ok = delta > 0 and t2 * delta * delta >= threshold2
            checks.append({'i': i, 'active': False, 'delta': delta,
                           'square': t2 * delta * delta, 'threshold2': threshold2,
                           'passed': ok})
            good = good and ok
        if not good:
            continue
        active_set = set(active)
        forms = tuple((p[i] / mass, p[i] * (mu-v[i]))
                      if i in active_set else (F(0), F(0)) for i in range(len(p)))
        assert sum((x[0] for x in forms), F(0)) == 1
        assert sum((x[1] for x in forms), F(0)) == 0
        divergence = d0 + t2 * var
        assert 0 <= divergence < beta * beta * h
        assert t2 == beta * beta - divergence / h
        return {'kind': 'threshold', 'active': active, 'p': p, 'values': v,
                'h': h, 'beta': beta, 'mass': mass, 'mu': mu,
                'variance_active': var, 'D0': d0, 't2': t2,
                'chi_squared': divergence, 'q_forms': forms,
                'value_c': mu + h * beta, 'value_rad': a * (h + var),
                'kkt_checks': checks}
    raise ArithmeticError('No exact positive-support KKT candidate')


def solution_value_interval(solution, bits=96):
    lo, hi = affine_sqrt_interval(solution['value_c'], -1,
                                  solution['value_rad'], bits)
    if lo == hi:
        return lo, hi
    return dyadic_interval(lo, hi, bits)


def solution_q_intervals(solution, bits=96):
    result = []
    for a, b in solution['q_forms']:
        lo, hi = affine_sqrt_interval(a, b, solution['t2'], bits)
        lo, hi = max(F(0), lo), min(F(1), hi)
        assert lo <= hi
        result.append((lo, hi))
    assert sum(x[0] for x in result) <= 1 <= sum(x[1] for x in result)
    return tuple(result)


def value_interval(values, counts, h, beta, bits=96):
    return solution_value_interval(active_solution(values, counts, h, beta), bits)


def old_value_interval(values, counts, h, beta, bits=96):
    p = probabilities(counts)
    if len(values) != len(p):
        raise ValueError('Same finite ordered states')
    v = tuple(rational(x) for x in values)
    h, beta = rational(h), rational(beta)
    if h <= 0 or beta < 0:
        raise ValueError('h positive and beta nonnegative')
    m = sum((a*b for a, b in zip(p, v)), F(0))
    s = sum((a*(b-m)**2 for a, b in zip(p, v)), F(0))
    lo, hi = affine_sqrt_interval(m+h*beta, -1,
                                 beta*beta*h*(h+s), bits)
    t2 = beta*beta/(1+s/h)
    negative = [i for i in range(len(v)) if p[i] > 0 and v[i] > m
                and t2*(v[i]-m)**2 > 1]
    return {'value_interval': (lo, hi) if lo == hi else dyadic_interval(lo, hi, bits),
            'negative_q_indices_exact': negative, 'mean': m, 'variance': s}


def tv_counts(left, right):
    p, q = probabilities(left), probabilities(right)
    if len(p) != len(q):
        raise ValueError('Same complete state set')
    return sum((abs(a-b) for a, b in zip(p, q)), F(0)) / 2


def law_error_bound(span, beta, tv):
    span, beta, tv = map(rational, (span, beta, tv))
    if span < 0 or beta < 0 or not 0 <= tv <= 1:
        raise ValueError('Nonnegative span/beta and probability TV')
    return min(span, (span + beta*span*span/2)*tv)


def rank_bounds(errors, contraction):
    g = rational(contraction)
    if not 0 < g < 1 or not 1 <= len(errors) <= 9:
        raise ValueError('Finite ranks and strict contraction')
    out = []
    for error in errors:
        e = rational(error)
        if e < 0:
            raise ValueError('Nonnegative residual bound')
        r = e / (1-g)
        out.append(max(r, out[-1]+e) if out else r)
    return tuple(out)


def json_safe(x):
    if type(x) is F:
        x = rational(x)
        return {'n': str(x.numerator), 'd': str(x.denominator)}
    if type(x) in (list, tuple):
        return [json_safe(y) for y in x]
    if type(x) is dict:
        if any(type(k) is not str for k in x):
            raise TypeError('String keys required')
        return {k: json_safe(v) for k, v in x.items()}
    if x is None or type(x) in (int, str, bool):
        return x
    raise TypeError('No floating-point scientific serialization')
