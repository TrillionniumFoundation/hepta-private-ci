"""Exact necessary joint head/body radii for a fixed GELU feature pair."""
from fractions import Fraction as F
from math import isqrt


def sqrt_bounds(value, bits=160):
    value = F(value)
    if value < 0 or bits < 1:
        raise ValueError('nonnegative radicand and positive precision required')
    scale = 1 << bits
    floor = isqrt(value.numerator*scale*scale//value.denominator)
    lower = F(floor, scale)
    upper = lower if lower*lower == value else F(floor+1, scale)
    if not lower*lower <= value <= upper*upper:
        raise ArithmeticError('square-root enclosure failed')
    return lower, upper


def quadratic_radius_lower(a, b, gain):
    a, b, gain = F(a), F(b), F(gain)
    if a < 0 or b < 0 or (a == b == 0 and gain > 0):
        raise ValueError('nonnegative nontrivial gain bound required')
    if gain <= 0:
        return F(0)
    if a == 0:
        return gain/b
    upper = sqrt_bounds(b*b+4*a*gain)[1]
    lower = 2*gain/(b+upper)
    if lower < 0 or a*lower*lower+b*lower > gain:
        raise ArithmeticError('radius was not rounded downward')
    return lower


def joint_bounds(head_upper, body_upper, feature_difference_upper,
                 body_difference_upper, margin_lower, lipschitz=F(113, 100)):
    w, body, dh, wd, m, lip = map(F, [head_upper, body_upper,
        feature_difference_upper, body_difference_upper, margin_lower, lipschitz])
    if min(w, body, dh, lip) <= 0 or wd < 0 or m <= 0:
        raise ValueError('positive bound constants required')
    baseline = lip*w*wd
    coupling = lip*w*body*dh
    gain = m-baseline
    relative_linear = sqrt_bounds(baseline*baseline+coupling*coupling)[1]
    physical_linear = lip*sqrt_bounds(wd*wd+(w*dh)**2)[1]
    return {'baseline_absolute_margin_upper': baseline,
            'relative_coupling_upper': coupling, 'margin_lower': m,
            'relative_box_radius_lower': quadratic_radius_lower(coupling, baseline+coupling, gain),
            'relative_block_l2_radius_lower': quadratic_radius_lower(coupling/2, relative_linear, gain),
            'physical_block_l2_radius_lower': quadratic_radius_lower(lip*dh/2, physical_linear, gain),
            'quadratic_coefficients': {
                'relative_box': [coupling, baseline+coupling],
                'relative_block_l2': [coupling/2, relative_linear],
                'physical_block_l2': [lip*dh/2, physical_linear]},
            'required_gain_above_upper': max(F(0), gain)}


def conditional_body_relative_lower(head_relative_radius, head_upper, body_upper,
                                    feature_difference_upper, body_difference_upper,
                                    margin_lower, lipschitz=F(113, 100)):
    x, w, body, dh, wd, m, lip = map(F, [head_relative_radius, head_upper, body_upper,
        feature_difference_upper, body_difference_upper, margin_lower, lipschitz])
    if x < 0 or min(w, body, dh, m, lip) <= 0 or wd < 0:
        raise ValueError('invalid conditional-radius constants')
    return max(F(0), m/(lip*w*(1+x))-wd)/(body*dh)


def record(value):
    if isinstance(value, F):
        return {'n': str(value.numerator), 'd': str(value.denominator)}
    if isinstance(value, dict):
        return {k: record(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [record(v) for v in value]
    return value


def decimal_interval(value, digits=18):
    value = F(value)
    scale = 10**digits
    low = value.numerator*scale//value.denominator
    high = -((-value.numerator*scale)//value.denominator)
    def text(n):
        s = str(abs(n)).rjust(digits+1, '0')
        return ('-' if n < 0 else '')+s[:-digits]+'.'+s[-digits:]
    return {'lower': text(low), 'upper': text(high)}
