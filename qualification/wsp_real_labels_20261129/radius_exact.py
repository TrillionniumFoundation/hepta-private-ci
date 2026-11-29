"""Exact dyadic radius admission for represented F32 head bytes."""
import numpy as np


def words_as_integers(weight):
    words = np.asarray(weight, dtype='<f4').view('<u4').ravel()
    values = []
    for word in words:
        word = int(word)
        exponent = (word >> 23) & 255
        fraction = word & 0x7fffff
        if exponent == 255:
            raise ValueError('non-finite represented weight')
        magnitude = fraction if exponent == 0 else (fraction | 0x800000) << (exponent-1)
        values.append(-magnitude if word >> 31 else magnitude)
    return values


def admitted(weight, parent):
    a, b = words_as_integers(weight), words_as_integers(parent)
    if len(a) != len(b):
        raise ValueError('head shape')
    delta_square = sum((x-y)**2 for x, y in zip(a, b))
    parent_square = sum(x*x for x in b)
    return 25*delta_square <= parent_square


def represented_candidate(parent, delta, scale):
    """Bounded deterministic inward correction, then exact re-admission."""
    factor = float(scale)
    for correction in range(9):
        candidate = (parent + factor*delta).astype(np.float32)
        if admitted(candidate, parent):
            return candidate, {'requested_scale': scale, 'represented_scale': factor,
                               'inward_corrections': correction, 'exact_radius_pass': True}
        factor *= 1.-2.**-20
    raise ValueError('represented head exceeds .2 radius after eight inward corrections')
