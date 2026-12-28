"""Bounded strict real softmax of original F64 words, not libm exp values."""
from fractions import Fraction
from vendor_q192.dyadic import Math, Trace, I, S
from vendor_q192.words import Word, binary64
from vendor_q192.math_cells import exp_nonpositive
from . import contract as C
from .law import allocate


class FixedMath(Math):
    def __init__(self, guard):
        super().__init__()
        if not callable(guard): raise TypeError('Explicit cooperative work guard')
        self.guard = guard

    def bump(self, name=None, n=1):
        super().bump(name, n)
        if self.ops > C.MAX_MATH_OPS:
            raise RuntimeError('This law preparation operation cap')
        if name is not None and (name not in C.COUNTS or self.counts[name] > C.COUNTS[name]):
            raise RuntimeError('This law preparation primitive cap')
        if self.ops % 128 == 0: self.guard()


def _unit(math, retain, label, request, function):
    trace = Trace()
    C.keep(retain, label + '.request', request)
    try:
        result = function(trace)
        value = {'result': result.saved(), 'trace': trace.saved(),
                 'cumulative_ops': math.ops, 'cumulative_counts': dict(math.counts)}
        receipt = C.keep(retain, label + '.return', value)
        return result, receipt
    except BaseException as exc:
        try:
            C.keep(retain, label + '.failure', {'type': type(exc).__name__, 'message': str(exc),
                'trace': trace.saved(), 'cumulative_ops': math.ops,
                'cumulative_counts': dict(math.counts)})
        except BaseException as secondary:
            exc.add_note('Primitive failure prefix could not be retained: ' + repr(secondary))
        raise


def prepare_log_words(role, word_hexes, visible_context, *, allowed=None, retain, guard):
    """Input words define real ell; the reference is exp(ell)/sum exp(ell).

The source never accepts a quality, target, reward or sampled outcome. Existing
F64 log-policy values and ideal upstream pre-log softmax are different inputs.
"""
    ctx = C.context(visible_context)
    if role == 'ascii94':
        if allowed is not None or type(word_hexes) is not tuple or len(word_hexes) != 94:
            raise ValueError('Complete input-visible 94-ASCII support')
        labels, selected = C.ASCII, word_hexes
    elif role == 'event_log_reference':
        if allowed is not None or type(word_hexes) is not tuple or len(word_hexes) != 2:
            raise ValueError('Two saved H-event log words, explicitly separate from C0 raw weights')
        labels, selected = C.EVENTS, word_hexes
    elif role == 'action':
        if (type(allowed) is not tuple or len(allowed) != 5 or not allowed[0]
                or any(type(x) is not bool for x in allowed)
                or type(word_hexes) is not tuple or len(word_hexes) != 5
                or any((w is None) != (not a) for w, a in zip(word_hexes, allowed))):
            raise ValueError('Same explicit feasible support as the actual policy; absent logs are None')
        labels = tuple(x for x, a in zip(C.ACTIONS, allowed) if a)
        selected = tuple(x for x, a in zip(word_hexes, allowed) if a)
    else:
        raise ValueError('This entry prepares only log-word laws')
    request = {'schema': C.PROFILE + '.log_request', 'role': role,
        'word_hexes_le': list(word_hexes), 'allowed': None if allowed is None else list(allowed),
        'context': ctx, 'coefficient_semantics': 'retained finite words as exact real log weights'}
    C.keep(retain, 'sampler.prepare_log_words.request', request)
    words = tuple(Word(x) for x in selected)
    exact = tuple(Fraction(*w.ratio()) for w in words)
    if any(abs(x) > 256 for x in exact): raise ValueError('Fixed finite log-word box [-256,256]')
    anchor = max(exact)
    math = FixedMath(guard)
    bounds = []; receipts = []
    for index, ell in enumerate(exact):
        guard()
        shifted = ell-anchor
        x = math.q(shifted.numerator, shifted.denominator)
        interval, receipt = _unit(math, retain, 'sampler.exp.' + str(index),
            {'index': index, 'input_f64_le': words[index].le, 'anchor': C.frac(anchor),
             'exact_shift': C.frac(shifted), 'outward_shift_q192_hex': x.saved()},
            lambda trace, x=x: exp_nonpositive(math, x, trace))
        if not 0 <= interval.lo <= interval.hi <= S or interval.hi == 0:
            raise ArithmeticError('Positive real exponential with outward [0,1] enclosure')
        if shifted == 0 and interval != I(S, S):
            raise ArithmeticError('The exact anchor exponential must be one')
        bounds.append(interval); receipts.append(receipt)
    lo, hi = sum(x.lo for x in bounds), sum(x.hi for x in bounds)
    if not S <= lo <= hi <= len(labels)*S: raise ArithmeticError('Anchored positive total mass')
    reference = tuple(x.lo+x.hi for x in bounds)
    interval_tv = min(Fraction(1), Fraction(hi-lo, 2*lo))
    def normalizer(trace):
        math.initialize_ln2(trace)
        log_mass = math.log(I(lo, hi), trace)
        return math.add(math.q(anchor.numerator, anchor.denominator), log_mass)
    log_z, normalizer_receipt = _unit(math, retain, 'sampler.normalizer',
        {'anchor': C.frac(anchor), 'anchored_exp_sum_q192_hex': I(lo, hi).saved()}, normalizer)
    mass_offset = math.neg(math.divide_int(log_z, 4))
    definition = {'input_semantics': 'real exp of retained finite F64 log-weight words',
        'input_role': role,
        'word_hexes_le': list(selected), 'anchor': C.frac(anchor),
        'exp_bounds_q192_hex': [x.saved() for x in bounds],
        'exp_mass_q192_hex': I(lo, hi).saved(),
        'strict_ideal_probability_bounds': [
            [C.frac(Fraction(x.lo, hi)), C.frac(Fraction(x.hi, lo))] for x in bounds],
        'zero_lower_bounds_are_not_zero_real_probabilities': [i for i, x in enumerate(bounds) if x.lo == 0],
        'log_total_real_mass_q192_hex': log_z.saved(),
        'raw_CE_eta4_mass_offset_q192_hex': mass_offset.saved(),
        'mass_offset_is_value_semantics_not_an_added_cash_charge': True,
        'upstream_libm_log_or_model_error_enclosed': False}
    output_role = 'event' if role == 'event_log_reference' else role
    law = allocate(output_role, labels, reference, ctx, interval_tv=interval_tv, extra=definition)
    value = {'law': law, 'exp_receipts': receipts, 'normalizer_receipt': normalizer_receipt,
        'math_ops': math.ops, 'math_counts': dict(math.counts),
        'strict_kernel_source_manifest': 'f3148b9cc90bdf1369cf4383bfbe1637d0dd7cea56e53c495b7b59420562e773',
        'randomness_read': False, 'targets_read': False}
    receipt = C.keep(retain, 'sampler.prepare_log_words.return', value)
    return {'value': value, 'receipt': receipt}


def prepare_event_words(q_le, p_le, visible_context, *, retain):
    """Exact normalization of the original interior two-atom wire words.

The sampled probabilities are not silently put back into the historical
normalized-wire worker. Original increment and clock words remain separate.
"""
    ctx = C.context(visible_context)
    C.keep(retain, 'sampler.prepare_event.request', {'q_f64_le': q_le, 'p_f64_le': p_le,
                                                   'context': ctx})
    qword, pword = Word(q_le), Word(p_le)
    q, p = Fraction(*qword.ratio()), Fraction(*pword.ratio())
    if not Fraction(1, 16) <= p <= Fraction(15, 16) or not 0 < q <= 1:
        raise ValueError('Original interior event input domain')
    complement = 1-p
    if binary64(complement.numerator, complement.denominator).le != qword.le:
        raise ValueError('Original wire q = RN64(1-p), not an invented normalized input')
    denominator = max(q.denominator, p.denominator)
    if denominator % q.denominator or denominator % p.denominator:
        raise ArithmeticError('Binary64 rational denominators are powers of two')
    weights = (q.numerator*(denominator//q.denominator), p.numerator*(denominator//p.denominator))
    definition = {'input_semantics': 'exact normalized retained positive q/p words',
        'q_f64_le': q_le, 'p_f64_le': p_le, 'raw_mass_exact': C.frac(q+p),
        'normalized_reference': [C.frac(q/(q+p)), C.frac(p/(q+p))],
        'event_log_words_are_a_separate_H_reference': True,
        'increment_words_or_duration_recomputed': False,
        'sampler_counts_are_not_historical_native_wire_inputs': True}
    law = allocate('event', C.EVENTS, weights, ctx, interval_tv=Fraction(), extra=definition)
    receipt = C.keep(retain, 'sampler.prepare_event.return', {'law': law, 'exp_calls': 0,
        'exact_binary64_complement_conversions': 1, 'targets_read': False, 'randomness_read': False})
    return {'value': {'law': law}, 'receipt': receipt}
