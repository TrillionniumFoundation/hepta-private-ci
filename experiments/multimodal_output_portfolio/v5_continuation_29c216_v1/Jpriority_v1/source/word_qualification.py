"""Seven fixed word-kernel groups; no NumPy, model, QP or actual owner data."""
from fractions import Fraction as F
import struct
import word_direction as W


def run(retain, check):
    counts = {'requests': 0, 'returns': 0, 'expected_rejections': 0, 'checks': 0}
    outcomes = []
    def keep(label, value):
        check(); return W._retained(retain, label, value)
    def call(case, payload, fn, rejected=None):
        counts['requests'] += 1
        # Payload contains all fixed word arguments and callback semantics.
        retain('qualification.request', {'case': case, 'input': payload})
        try:
            value = fn()
        except Exception as exc:
            retain('qualification.exception', {'case': case, 'type': type(exc).__name__,
                'message': str(exc), 'expected': None if rejected is None else rejected.__name__})
            if rejected is None or not isinstance(exc, rejected): raise
            counts['expected_rejections'] += 1
            outcomes.append({'case': case, 'expected_rejection': type(exc).__name__})
            return None
        retain('qualification.return', {'case': case, 'value': value})
        counts['returns'] += 1
        if rejected is not None: raise AssertionError('Expected refusal was not observed')
        outcomes.append({'case': case, 'returned': True})
        return value
    def require(case, name, yes, observed):
        retain('qualification.check', {'case': case, 'name': name,
                                      'passed': bool(yes), 'observed': observed})
        counts['checks'] += 1
        if not yes: raise AssertionError(case + ': ' + name)
    def u64(words): return b''.join(struct.pack('<Q', x) for x in words)
    def u32(words): return b''.join(struct.pack('<I', x) for x in words)
    def i32(words): return b''.join(struct.pack('<i', x) for x in words)
    def ints(raw): return tuple(x[0] for x in struct.iter_unpack('<i', raw))
    def proxy(case, words):
        raw = u64(words)
        return call(case, {'words': raw, 'count': len(words)},
                    lambda: W.proxy_column(raw, len(words), check=check))
    value = proxy('W01', (0x3ff0000000000000, 0xbff0000000000000,
        0x3ea0000000000000, 0x3eb8000000000000, 0x3ec4000000000000,
        0xbeb8000000000000, 0, 0x8000000000000000))
    require('W01', 'normal scale', value['scale_power_of_two_exponent'] == 0, value)
    require('W01', 'ties to even and signed zeros',
            ints(value['proxy_i32le']) == (1048576, -1048576, 0, 2, 2, -2, 0, 0), value)
    value = proxy('W02', (1, 2, 0x8000000000000001))
    require('W02', 'subnormal exponent', value['scale_power_of_two_exponent'] == -1073, value)
    require('W02', 'subnormal scaled words', ints(value['proxy_i32le']) == (524288, 1048576, -524288), value)
    value = proxy('W03', (0x7fefffffffffffff, 0xffefffffffffffff))
    require('W03', 'power may exceed finite F64 scalar', value['scale_power_of_two_exponent'] == 1024, value)
    require('W03', 'max finite proxy', ints(value['proxy_i32le']) == (1048576, -1048576), value)
    columns = tuple(i32(x) for x in ((1048576,0), (0,1048576), (524288,524288), (0,0), (-1048576,0)))
    value = call('W04', {'columns': columns, 'count': 2},
        lambda: W.exact_proxy_gram(columns, 2, check=check, retain_block=keep))
    expected = ((F(1),F(0),F(1,2),F(0),F(-1)),
                (F(0),F(1),F(1,2),F(0),F(0)),
                (F(1,2),F(1,2),F(1,2),F(0),F(-1,2)),
                (F(0),)*5, (F(-1),F(0),F(-1,2),F(0),F(1)))
    require('W04', 'complete independently specified Gram', value['gram'] == expected, value)
    require('W04', 'one block and 30 integer products', (value['blocks'],value['integer_products']) == (1,30), value)
    one, two, negone = 0x3ff0000000000000, 0x4000000000000000, 0xbff0000000000000
    columns = tuple(u64(x) for x in ((two,one), (0,negone), (0,0), (one,0), (negone,0)))
    old, new = u32((0x3fc00000,0x3fc00000)), u32((0x3fc00000,0x3fbfffff))
    value = call('W05', {'columns': columns, 'old': old, 'new': new, 'count': 2},
        lambda: W.exact_actual_slopes(columns, old, new, 2, check=check, retain_block=keep))
    require('W05', 'original-word signs after F32 rounding',
            value['exact_original_word_slopes'] == (-F(1,2**23), F(1,2**23), F(0), F(0), F(0)), value)
    require('W05', 'changed candidate refused', value['word_change'] and not value['J_strict_H_weak'], value)
    columns = tuple(u64(x) for x in ((one,0), (0,one), (one,one), (0,0), (one,0)))
    old, new = u32((0,0)), u32((1,1))
    value = call('W06.positive', {'columns': columns, 'old': old, 'new': new, 'count': 2},
        lambda: W.exact_actual_slopes(columns, old, new, 2, check=check, retain_block=keep))
    require('W06.positive', 'subnormal actual differences retained exactly', value['exact_original_word_slopes'] ==
            (F(1,2**149), F(1,2**149), F(1,2**148), F(0), F(1,2**149)), value)
    require('W06.positive', 'conditional filter only', value['J_strict_H_weak'] and value['word_change']
            and not value['real_hard_gradient_claimed'] and not value['hard_endpoint_improvement_claimed'], value)
    value = call('W06.null', {'columns': columns, 'old': old, 'new': old, 'count': 2},
        lambda: W.exact_actual_slopes(columns, old, old, 2, check=check, retain_block=keep))
    require('W06.null', 'zero actual slopes', value['exact_original_word_slopes'] == (F(0),)*5, value)
    require('W06.null', 'no word change refused', not value['word_change'] and not value['J_strict_H_weak'], value)
    bad = u64((0x7ff0000000000000,))
    call('W07.infinity', {'words': bad, 'count': 1}, lambda: W.proxy_column(bad, 1, check=check), ValueError)
    require('W07.infinity', 'refusal recorded', outcomes[-1].get('expected_rejection') == 'ValueError', outcomes[-1])
    badcols = (i32((1048577,)),) + (i32((0,)),)*4
    call('W07.range', {'columns': badcols, 'count': 1},
        lambda: W.exact_proxy_gram(badcols, 1, check=check, retain_block=keep), ValueError)
    require('W07.range', 'refusal recorded', outcomes[-1].get('expected_rejection') == 'ValueError', outcomes[-1])
    call('W07.count', {'words': b'', 'count': W.MAX_COORDINATES+1},
        lambda: W.proxy_column(b'', W.MAX_COORDINATES+1, check=check), ValueError)
    require('W07.count', 'refusal recorded', outcomes[-1].get('expected_rejection') == 'ValueError', outcomes[-1])
    zeros = (i32((0,)),)*5
    def refuse_ack(label, value):
        retain('qualification.injected_ack.return', {'label': label, 'full_value': value,
                                                     'returned_to_kernel': {'durable': False}})
        return {'durable': False}
    call('W07.ack', {'columns': zeros, 'count': 1, 'block_callback': 'returns durable=False; no ACK'},
        lambda: W.exact_proxy_gram(zeros, 1, check=check,
                                  retain_block=refuse_ack), ValueError)
    require('W07.ack', 'refusal recorded', outcomes[-1].get('expected_rejection') == 'ValueError', outcomes[-1])
    result = {'schema': 'ndu.shared-W.word-kernel-fixed-seven.v1', 'passed': True,
        'groups': 7, 'counts': counts, 'outcomes': tuple(outcomes),
        'new_QP_model_native_target_or_candidate_calls': 0,
        'actual_shared_W_proposal_or_endpoint_qualified': False}
    retain('qualification.complete', result)
    return result
