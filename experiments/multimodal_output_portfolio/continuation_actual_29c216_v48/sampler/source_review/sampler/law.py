"""Exact integer allocation and conditional-uniform 128-bit categorical draw."""
from fractions import Fraction
from . import contract as C


def allocate(role, labels, weights, visible_context, *, interval_tv, extra):
    if (type(labels) is not tuple or type(weights) is not tuple or not 1 <= len(labels) <= 94
            or len(labels) != len(weights) or len(set(labels)) != len(labels)
            or any(type(x) is not int or x <= 0 or x.bit_length() > 1100 for x in weights)):
        raise ValueError('Complete ordered strictly positive integer reference weights')
    if role not in ('ascii94', 'action', 'event'):
        raise ValueError('Explicit law role')
    expected = C.ASCII if role == 'ascii94' else C.EVENTS if role == 'event' else C.ACTIONS
    if role == 'action':
        if labels[0] != 'stop' or tuple(x for x in expected if x in labels) != labels:
            raise ValueError('Original action order, feasible Stop, input-only mask')
    elif labels != expected:
        raise ValueError('Complete fixed ASCII/event support')
    ctx = C.context(visible_context)
    if type(interval_tv) is not Fraction or not 0 <= interval_tv <= 1:
        raise ValueError('Exact probability enclosure error bound')
    n, total, prefix = len(labels), sum(weights), 0
    cuts = [0]
    for i, weight in enumerate(weights, 1):
        prefix += weight
        cuts.append(i + (C.M - n) * prefix // total)
    counts = tuple(b-a for a, b in zip(cuts, cuts[1:]))
    if cuts[-1] != C.M or any(x < 1 for x in counts):
        raise ArithmeticError('Positive complete partition of the 128-bit range')
    machine_tv = Fraction(sum(abs(c*total-C.M*w) for c, w in zip(counts, weights)),
                          2*C.M*total)
    universal = Fraction(3*n-2, 2*C.M)
    if machine_tv > universal:
        raise ArithmeticError('Proved mandatory-one/CDF-floor discrepancy bound')
    law = {'schema': C.PROFILE + '.law', 'role': role, 'labels': list(labels),
        'context': ctx, 'random_bits': C.RANDOM_BITS, 'random_endian': 'big',
        'reference_weights_hex': [format(x, 'x') for x in weights],
        'counts_hex': [format(x, 'x') for x in counts],
        'cuts_hex': [format(x, 'x') for x in cuts],
        'reference_to_ideal_TV_upper': C.frac(interval_tv),
        'machine_to_reference_TV_exact': C.frac(machine_tv),
        'machine_to_ideal_TV_upper': C.frac(min(Fraction(1), machine_tv+interval_tv)),
        'allocation_universal_TV_upper': C.frac(universal), 'definition': extra}
    law['identity'] = C.digest(law)
    return law


def validate(law):
    if type(law) is not dict or law.get('schema') != C.PROFILE + '.law':
        raise ValueError('This finite-law schema')
    bare = {k: v for k, v in law.items() if k != 'identity'}
    if C.sha(law.get('identity')) != C.digest(bare): raise ValueError('Law byte identity')
    if law.get('random_bits') != 128 or law.get('random_endian') != 'big':
        raise ValueError('Fixed random integer convention')
    C.context(law['context'])
    labels = law['labels']
    if type(labels) is not list or not 1 <= len(labels) <= 94:
        raise ValueError('Bounded support')
    def ints(seq, bound):
        if type(seq) is not list or any(type(s) is not str or len(s) > 300 for s in seq):
            raise ValueError('Bounded integer-hex vector')
        out = tuple(int(s, 16) for s in seq)
        if any(v < 0 or v.bit_length() > bound or format(v, 'x') != s for v, s in zip(out, seq)):
            raise ValueError('Canonical nonnegative integer hex')
        return out
    counts, cuts = ints(law['counts_hex'], 129), ints(law['cuts_hex'], 129)
    weights = ints(law['reference_weights_hex'], 1100)
    if (len(counts) != len(labels) or len(cuts) != len(labels)+1 or cuts[0] != 0
            or cuts[-1] != C.M or any(x < 1 for x in counts)
            or counts != tuple(b-a for a, b in zip(cuts, cuts[1:]))):
        raise ValueError('Complete positive finite partition')
    rebuilt = allocate(law['role'], tuple(labels), weights, law['context'],
        interval_tv=C.unfrac(law['reference_to_ideal_TV_upper']), extra=law['definition'])
    if rebuilt != law: raise ValueError('Same exact allocation and error arithmetic')
    return counts, cuts


def locate(cuts, u):
    if type(u) is not int or not 0 <= u < C.M:
        raise ValueError('One exact unsigned 128-bit integer')
    for i in range(len(cuts)-1):
        if cuts[i] <= u < cuts[i+1]: return i
    raise ArithmeticError('Complete finite partition')


def draw(law, random_bytes, *, retain):
    request = {'law_identity': law.get('identity') if type(law) is dict else None,
               'random_bytes_hex': random_bytes.hex() if type(random_bytes) is bytes else None,
               'random_source_distribution_verified_here': False}
    C.keep(retain, 'sampler.draw.request', request)
    counts, cuts = validate(law)
    if type(random_bytes) is not bytes or len(random_bytes) != 16:
        raise ValueError('Exactly sixteen caller-supplied random bytes; no modulo or retry')
    u = int.from_bytes(random_bytes, 'big')
    selected = locate(cuts, u)
    value = {'schema': C.PROFILE + '.draw', 'law_identity': law['identity'],
        'index': selected, 'label': law['labels'][selected], 'random_bytes_hex': random_bytes.hex(),
        'count_hex': format(counts[selected], 'x'),
        'probability_exact': C.frac(Fraction(counts[selected], C.M)),
        'randomness_premise': 'uniform 128-bit word conditional on the visible past; external premise',
        'random_bytes_consumed': 16, 'rejections': 0, 'modulo_reduction': False}
    receipt = C.keep(retain, 'sampler.draw.return', value)
    return {'value': value, 'receipt': receipt}


def draw_system(law, *, retain):
    """Optional OS source. Its statistical premise is not proved by the API call."""
    import os
    C.keep(retain, 'sampler.system_entropy.request', {'bytes': 16, 'source': 'os.urandom'})
    word = os.urandom(16)
    C.keep(retain, 'sampler.system_entropy.return', {'bytes_hex': word.hex(),
        'uniformity_proved_by_this_program': False, 'future_words_assumed_conditionally_independent': True})
    return draw(law, word, retain=retain)
