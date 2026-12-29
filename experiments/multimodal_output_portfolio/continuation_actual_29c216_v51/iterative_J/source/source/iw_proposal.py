"""The same fixed dyadic20/1-16 F32 rule, now using one fresh actual J bar."""
from fractions import Fraction
import struct
import iw_contract as R
from iw_projection import pin


def exact_J_slope(raw_g, old, trial, *, retain, check):
    import word_direction as W
    count = R.SHAPE[0] * R.SHAPE[1]
    W._data(raw_g, 8, count); W._data(old, 4, count); W._data(trial, 4, count)
    total = blocks = 0
    for start in range(0, count, W.CHUNK):
        check(); stop = min(count, start + W.CHUNK)
        displacement = tuple(W._f32_fixed(b[0]) - W._f32_fixed(a[0]) for a, b in zip(
            struct.iter_unpack('<I', old[4*start:4*stop]), struct.iter_unpack('<I', trial[4*start:4*stop])))
        partial = sum(W._f64_fixed(w[0]) * dx for w, dx in zip(
            struct.iter_unpack('<Q', raw_g[8*start:8*stop]), displacement))
        total += partial; blocks += 1
        if abs(total).bit_length() > W.MAX_EXACT_INTEGER_BITS: raise ArithmeticError('Exact J word-dot bound')
        W._retained(retain, 'iw.word_slope.block', {'start': start, 'stop': stop,
            'gradient': pin(raw_g), 'old_W': pin(old), 'trial_W': pin(trial),
            'partial_numerator': str(partial), 'cumulative_numerator': str(total),
            'denominator_power': W.EXACT_SLOPE_DENOMINATOR_BITS})
    return {'numerator': str(total), 'denominator': str(1 << W.EXACT_SLOPE_DENOMINATOR_BITS),
            'strictly_positive': total > 0, 'blocks': blocks, 'integer_products': count}


def propose(raw_W, bar, *, retain, check, np):
    import gc_contract as C
    import word_direction as W
    value = bar['value']; count = R.SHAPE[0] * R.SHAPE[1]
    raw_g = value['gradient_F64_exact_promotion']
    if value['W'] != pin(raw_W) or value['column'] != 'J' or len(raw_g) != 8 * count:
        raise ValueError('Fresh current-owner complete J column')
    proxy = W.proxy_column(raw_g, count, check=check)
    proxy_ack = C.keep(retain, 'iw.proposal.proxy_return', W.exact_projection(proxy))
    if proxy['all_zero']:
        result = {'status': 'HOLD_ZERO_CONDITIONAL_J', 'old_W': pin(raw_W), 'trial_W': None,
            'proxy_receipt': proxy_ack, 'original_J_bar_receipt': bar['receipt'], 'step': R.STEP}
        return {'value': result, 'receipt': C.keep(retain, 'iw.proposal.return', result), 'raw_W': None}
    direction = np.frombuffer(proxy['proxy_i32le'], dtype='<i4').astype('<f8') / float(W.PROXY_SCALE)
    old = np.frombuffer(raw_W, dtype='<f4').reshape(R.SHAPE)
    if np.max(np.abs(direction)) > 1.0: raise ValueError('One fixed normalized dyadic proxy')
    trial64 = old.astype('<f8') + R.STEP * direction.reshape(R.SHAPE)
    trial = trial64.astype('<f4')
    if not np.isfinite(trial64).all() or not np.isfinite(trial).all(): raise ValueError('Finite F32 proposed owner')
    raw_trial = trial.tobytes()
    slope = exact_J_slope(raw_g, raw_W, raw_trial, retain=retain, check=check)
    status = ('HOLD_NO_F32_WORD_CHANGE' if raw_trial == raw_W else
              'CANDIDATE' if slope['strictly_positive'] else 'HOLD_CONDITIONAL_J_WORD_SLOPE')
    result = {'schema': 'ndu.iterative-shared-W.proposal.v1', 'status': status,
        'old_W': pin(raw_W), 'trial_W': pin(raw_trial), 'proxy_receipt': proxy_ack,
        'original_J_bar_receipt': bar['receipt'], 'step': R.STEP, 'exact_J_word_slope': slope,
        'trial_W_f32le': raw_trial, 'direction': 'fresh-J-only-dyadic20',
        'quality_floor_or_H_gradient_filter': False, 'backtracking_or_other_step': False,
        'conditional_word_slope_is_not_hard_endpoint_acceptance': True}
    return {'value': result, 'receipt': C.keep(retain, 'iw.proposal.return', result), 'raw_W': raw_trial}


def decide(before, after, *, retain):
    import gc_contract as C
    if len(before) != 5 or len(after) != 5: raise ValueError('J and all four reported hard qualities')
    delta = tuple(Fraction.from_float(float(b)) - Fraction.from_float(float(a)) for a, b in zip(before, after))
    accepted = delta[0] > 0
    result = {'schema': 'ndu.iterative-shared-W.endpoint-decision.v1',
        'decision': 'ACCEPT_IMPLEMENTED_WORD_ENDPOINT' if accepted else 'HOLD_NO_STRICT_J_PROGRESS',
        'accepted': accepted, 'columns': R.COLUMNS,
        'before_words': tuple(struct.pack('<d', float(x)).hex() for x in before),
        'after_words': tuple(struct.pack('<d', float(x)).hex() for x in after),
        'exact_word_differences': tuple({'numerator': str(x.numerator), 'denominator': str(x.denominator)} for x in delta),
        'four_H_non_decrease_diagnostic_only': tuple(x >= 0 for x in delta[1:]),
        'four_H_floors_required': False, 'gradient_acceptance_used': False,
        'real_NDU_or_global_optimality_certified': False, 'external_adoption': False}
    return {'value': result, 'receipt': C.keep(retain, 'iw.complete_endpoint_decision', result)}
