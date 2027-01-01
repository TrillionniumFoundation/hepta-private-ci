"""Exact outer/inner optimality regions for finite affine utility families."""
from dataclasses import dataclass
from fractions import Fraction as F


def rational(value):
    if not isinstance(value, str) or len(value) > 2500:
        raise ValueError('RATIONAL_ENCODING')
    try:
        q = F(value)
    except (ValueError, ZeroDivisionError):
        raise ValueError('RATIONAL_ENCODING') from None
    if str(q) != value or max(q.numerator.bit_length(), q.denominator.bit_length()) > 4096:
        raise ValueError('RATIONAL_CANONICAL_OR_BITS')
    return q


@dataclass(frozen=True)
class Line:
    name: str
    mean_low: F
    mean_high: F
    risk_low: F
    risk_high: F

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name or len(self.name) > 64:
            raise ValueError('LINE_NAME')
        if not all(type(x) is F for x in self.values()):
            raise ValueError('LINE_RATIONAL_TYPE')
        if self.mean_low > self.mean_high or self.risk_low > self.risk_high:
            raise ValueError('REVERSED_INTERVAL')

    def values(self):
        return self.mean_low, self.mean_high, self.risk_low, self.risk_high

    def bounds(self, k):
        if type(k) is not F or k < 0:
            raise ValueError('KAPPA_DOMAIN')
        return self.mean_low-k*self.risk_high, self.mean_high-k*self.risk_low


def validate(lines):
    if not 1 <= len(lines) <= 32 or len({x.name for x in lines}) != len(lines):
        raise ValueError('FAMILY_SIZE_OR_DUPLICATE')


def region(lines, index, possible):
    """Intersect a-k*d >= 0; None endpoint denotes infinity, not missing data."""
    validate(lines)
    if type(index) is not int or not 0 <= index < len(lines) or type(possible) is not bool:
        raise ValueError('REGION_ARGUMENT')
    i = lines[index]
    lo, hi = F(0), None
    inequalities = []
    for j in lines:
        if j.name == i.name:
            continue
        if possible:
            a, d = i.mean_high-j.mean_low, i.risk_low-j.risk_high
        else:
            a, d = i.mean_low-j.mean_high, i.risk_high-j.risk_low
        inequalities.append({'opponent': j.name, 'a': str(a), 'd': str(d)})
        if d == 0 and a < 0:
            return {'empty': True, 'lower': None, 'upper': None,
                    'failed_opponent': j.name, 'inequalities': inequalities}
        if d > 0:
            hi = a/d if hi is None else min(hi, a/d)
        elif d < 0:
            lo = max(lo, a/d)
        if hi is not None and hi < lo:
            return {'empty': True, 'lower': None, 'upper': None,
                    'failed_opponent': j.name, 'inequalities': inequalities}
    return {'empty': False, 'lower': str(lo), 'upper': None if hi is None else str(hi),
            'failed_opponent': None, 'inequalities': inequalities}


def contains(reg, k):
    return (not reg['empty'] and k >= F(reg['lower']) and
            (reg['upper'] is None or k <= F(reg['upper'])))


def c_stop_witness(candidate, comparator):
    """Sufficient pointwise domination by the max of comparator and root STOP."""
    i, c = candidate, comparator
    if i.mean_high <= 0 and i.risk_low >= 0:
        return {'proved': True, 'strict_everywhere': i.mean_high < 0,
                'mode': 'STOP_ONLY', 'cutoff': None}
    if i.mean_high <= 0 or i.risk_low <= 0:
        return {'proved': False, 'strict_everywhere': False, 'mode': 'NOT_PROVED'}
    t = i.mean_high/i.risk_low
    d0 = c.mean_low-i.mean_high
    dt = c.mean_low-t*c.risk_high
    return {'proved': d0 >= 0 and dt >= 0, 'strict_everywhere': d0 > 0 and dt > 0,
            'mode': 'C_THEN_STOP', 'cutoff': str(t),
            'comparator_minus_candidate_at_zero': str(d0),
            'comparator_minus_candidate_at_cutoff': str(dt)}


def stop_crossing(line):
    if line.mean_low <= 0 or line.risk_low <= 0:
        return None
    return [str(line.mean_low/line.risk_high), str(line.mean_high/line.risk_low)]


def positive_pair_crossing(i, c):
    """Enclose (mu_c-mu_i)/(risk_c-risk_i) only when both gaps are positive."""
    ml, mh = c.mean_low-i.mean_high, c.mean_high-i.mean_low
    rl, rh = c.risk_low-i.risk_high, c.risk_high-i.risk_low
    if ml <= 0 or rl <= 0:
        return None
    return [str(ml/rh), str(mh/rl)]
