"""Exact small diagnostics. No F32 update, derivative, model or codec is run."""
from fractions import Fraction as F
from bounded_rational import Trace, Work, matrix, vector


def gram_slope_enclosures(center, error, coefficients, *, retain):
    trace, work = Trace(retain), Work()
    trace.emit('five_gram_error.request', {'center': center, 'absolute_error': error,
                                         'coefficients': coefficients})
    try:
        g, e, a = matrix(center, 5), matrix(error, 5), vector(coefficients, 5)
        if any(x < 0 for row in e for x in row):
            raise ValueError('Entrywise nonnegative externally justified absolute Gram errors')
        mid = tuple(work.dot(row, a) for row in g)
        radius = tuple(work.dot(row, tuple(abs(x) for x in a)) for row in e)
        lower = tuple(work.sub(x,r) for x,r in zip(mid,radius))
        upper = tuple(work.add(x,r) for x,r in zip(mid,radius))
        norm_mid = work.dot(a, mid)
        norm_radius = work.dot(tuple(abs(x) for x in a), radius)
        value = {'lower_slopes': lower, 'upper_slopes': upper,
            'norm_squared_interval': (work.sub(norm_mid,norm_radius),work.add(norm_mid,norm_radius)),
            'all_five_strict_if_error_is_valid': all(x > 0 for x in lower),
            'J_strict_H_weak_if_error_is_valid': lower[0] > 0 and all(x >= 0 for x in lower[1:]),
            'external_error_bound_verified_here': False,
            'scope': 'conditional linearized columns, not hard endpoint values'}
        trace.emit('five_gram_error.return', value)
        return value
    except Exception as exc:
        trace.emit('five_gram_error.failure', {'type': type(exc).__name__, 'message': str(exc)})
        raise


def _f32_word(word):
    if type(word) is not int or not 0 <= word < 1 << 32:
        raise ValueError('Unsigned binary32 word')
    sign = -1 if word >> 31 else 1
    exponent, fraction = (word >> 23) & 255, word & ((1 << 23) - 1)
    if exponent == 255:
        raise ValueError('Finite F32 words only')
    significand = fraction if exponent == 0 else (1 << 23) + fraction
    shift = -149 if exponent == 0 else exponent - 150
    return F(sign * significand * (1 << shift)) if shift >= 0 else F(sign * significand, 1 << -shift)


def landing(columns, old_words, new_words, ideal_delta, *, retain):
    trace, work = Trace(retain), Work()
    trace.emit('five_word_landing.request', {'columns': columns, 'old_f32_words': old_words,
        'new_f32_words': new_words, 'ideal_delta': ideal_delta})
    try:
        if (type(columns) is not tuple or len(columns) != 5
                or type(old_words) is not tuple or not 1 <= len(old_words) <= 8
                or type(new_words) is not tuple or len(new_words) != len(old_words)):
            raise ValueError('Five exact columns and one to eight explicit synthetic word coordinates')
        n = len(old_words); cols = tuple(vector(g, n) for g in columns)
        ideal = vector(ideal_delta, n)
        before, after = tuple(map(_f32_word,old_words)), tuple(map(_f32_word,new_words))
        delta = tuple(work.sub(y,x) for x,y in zip(before,after))
        slopes = tuple(work.dot(g,delta) for g in cols)
        ideal_slopes = tuple(work.dot(g,ideal) for g in cols)
        value = {'status': 'NO_WORD_CHANGE' if old_words == new_words else 'CHANGED_WORDS',
            'exact_before': before, 'exact_after': after, 'actual_displacement': delta,
            'actual_slopes': slopes, 'ideal_slopes': ideal_slopes,
            'displacement_norm_squared': work.dot(delta,delta),
            'J_strict_H_weak_for_supplied_columns': slopes[0] > 0 and all(x >= 0 for x in slopes[1:]),
            'cast_executed': False, 'rounding_origin_verified': False,
            'hard_endpoint_improvement_claimed': False}
        trace.emit('five_word_landing.return', value)
        return value
    except Exception as exc:
        trace.emit('five_word_landing.failure', {'type': type(exc).__name__, 'message': str(exc)})
        raise
