"""Necessary common-alpha feasibility for tie-aware bounded affine scores.

This consumes conditional score envelopes. It never authenticates their source
or claims that the actual floating scores are monotone.
"""
from fractions import Fraction
import math
import struct
import affine_envelope as A

F = Fraction
ONE_KEY = 0x3ff0000000000000


def word(key):
    if type(key) is not int or not 0 <= key <= ONE_KEY:
        raise ValueError('nonnegative finite F64 word key in [0,1]')
    return struct.unpack('<d', struct.pack('<Q', key))[0]


def key(value):
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError('finite parameter in [0,1]')
    # The admitted parameter domain uses the +0 key; -0 is numerically equal.
    return struct.unpack('<Q', struct.pack('<d', 0.0 if value == 0 else value))[0]


def checked(x):
    if not isinstance(x, F) or max(x.numerator.bit_length(), x.denominator.bit_length()) > 8192:
        raise ValueError('bounded exact rational coefficient')
    return x


def candidate_window(coefficients, legal, action, lo_key, hi_key, work, budget=lambda: None):
    """Return the inclusive F64-key window for all necessary inequalities.

    A nonempty result is only necessary. Every actual winning alpha is retained,
    conditional on all six score envelopes and the original lowest-index tie rule.
    """
    if len(coefficients) != 6 or len(legal) != 6 or any(type(x) is not bool for x in legal):
        raise ValueError('six complete action envelopes and masks')
    if type(action) is not int or not 0 <= action < 6 or not legal[action]:
        raise ValueError('one legal candidate action')
    if not lo_key <= hi_key:
        raise ValueError('inclusive parameter interval')
    lower, upper = F(word(lo_key)), F(word(hi_key))
    lower_open = upper_open = False
    cells = []
    for triple in coefficients:
        if len(triple) != 3:
            raise ValueError('intercept, slope and symmetric error required')
        a, b, e = map(checked, triple)
        if e < 0:
            raise ValueError('nonnegative score error')
        cells.append((a, b, e))
    work['candidate_windows_attempted'] = work.get('candidate_windows_attempted', 0) + 1
    for rival in range(6):
        if rival == action or not legal[rival]:
            continue
        budget()
        work['necessary_rival_inequalities'] = work.get('necessary_rival_inequalities', 0) + 1
        aa, ba, ea = cells[action]; aj, bj, ej = cells[rival]
        c, d = checked(aa - aj + ea + ej), checked(ba - bj)
        strict = rival < action
        if d == 0:
            if c < 0 or (strict and c == 0):
                work['empty_candidate_windows'] = work.get('empty_candidate_windows', 0) + 1
                return None
            continue
        threshold = checked(-c / d)
        if d > 0:
            if threshold > lower:
                lower, lower_open = threshold, strict
            elif threshold == lower:
                lower_open = lower_open or strict
        else:
            if threshold < upper:
                upper, upper_open = threshold, strict
            elif threshold == upper:
                upper_open = upper_open or strict
        if lower > upper or (lower == upper and (lower_open or upper_open)):
            work['empty_candidate_windows'] = work.get('empty_candidate_windows', 0) + 1
            return None
    # The surviving rational interval is within the original finite domain.
    lo, hi = A.outward(lower, False), A.outward(upper, True)
    if lower_open and F(lo) == lower:
        lo = math.nextafter(lo, math.inf)
    if upper_open and F(hi) == upper:
        hi = math.nextafter(hi, -math.inf)
    if lo > hi or lo > word(hi_key) or hi < word(lo_key):
        work['empty_candidate_windows'] = work.get('empty_candidate_windows', 0) + 1
        return None
    result = (key(lo), key(hi))
    if not lo_key <= result[0] <= result[1] <= hi_key:
        raise ArithmeticError('necessary window escaped its original domain')
    work['nonempty_candidate_windows'] = work.get('nonempty_candidate_windows', 0) + 1
    return result
