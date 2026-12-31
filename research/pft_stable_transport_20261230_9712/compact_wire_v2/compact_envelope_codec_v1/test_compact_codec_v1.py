"""One synthetic qualification suite; never opens real arrays or messages."""
from dataclasses import replace
from fractions import Fraction as F
import json
import random
import time
import compact_codec as codec
from affine_exact import Budget, Line, Segment
from ledger_model import Addition, Removal
from qualification_support import (COUNTS, CASES, TRACES, TIMINGS, SIZES,
    context, call, prepare, baseline, reject, case, reference_uint,
    reference_packet, roundtrip)


def fixed_domains():
    for domain in ((F(0), F(1)), (F(-2), F(3)), (F(2), F(2)), (F(-3), F(-3))):
        ctx = context(3, domain)
        raw = ((Line(F(1), F(-1)), Line(F(0), F(1)), Line(F(1, 2), F(0))),
               (Line(F(-9), F(0)),),
               (Line(F(2, 7), F(3, 5)), Line(F(-1, 3), F(-7, 11))))
        roundtrip(ctx, prepare(ctx, 'domains', raw), raw)
        roundtrip(ctx, Removal(ctx, 'domains'))
    return {'domains': 4, 'includes_singletons_and_negative_domain': True}


def seeded_oracle():
    rng = random.Random(629731)
    for index in range(8):
        ctx = context(1 + index % 4, (F(-2), F(3)))
        raw = tuple(tuple(Line(F(rng.randint(-12, 12), rng.randint(1, 11)),
                               F(rng.randint(-9, 9), rng.randint(1, 9)))
                          for _ in range(index + 1)) for _ in ctx.rows)
        roundtrip(ctx, prepare(ctx, 'seed-' + str(index), raw), raw)
    return {'seed': 629731, 'cases': 8}


def large_rationals():
    ctx = context(1)
    raw = ((Line(F(1, 1 << 137), F(17, (1 << 142) + 1)), Line(F(-1, 3), F(1, 7))),)
    roundtrip(ctx, prepare(ctx, 'large', raw), raw)


def history_semantics():
    ctx = context(2)
    a = prepare(ctx, 'a', ((Line(F(3), F(0)),), (Line(F(4), F(0)),)))
    b = prepare(ctx, 'b', ((Line(F(2), F(0)),), (Line(F(1), F(0)),)))
    remove = Removal(ctx, 'a')
    packets = {name: call('encode_message', ctx, msg) for name, msg in [('a', a), ('b', b), ('r', remove)]}
    baseline_state = baseline('empty', ctx)
    for message in (a, b, remove):
        baseline_state = baseline('apply', baseline_state, message)
    orders = ('abr', 'bar', 'rab', 'rba', 'arb', 'bra', 'aarbb', 'rraba')
    for order in orders:
        state = baseline('empty', ctx)
        for name in order:
            state = call('apply_packet', state, packets[name])
        assert state == baseline_state
    assert baseline_state.visible[0][0].alpha == 2 and baseline_state.visible[1][0].alpha == 1
    assert len(baseline_state.additions) == 2 and baseline_state.tombstones == ('a',)
    return {'message_orders': len(orders), 'withdrawal_reveals_other_batch': True}


def conflicting_raw_identity():
    ctx = context(1)
    a = prepare(ctx, 'a', ((Line(F(2), F(0)),),))
    same_visible = prepare(ctx, 'a', ((Line(F(2), F(0)), Line(F(-10), F(0))),))
    assert a.columns == same_visible.columns and a.raw_sha256 != same_visible.raw_sha256
    state = baseline('apply', baseline('empty', ctx), a)
    packet = roundtrip(ctx, same_visible)
    reject(lambda: call('apply_packet', state, packet), state)
    changed = prepare(ctx, 'a', ((Line(F(3), F(0)),),))
    reject(lambda: call('apply_packet', state, call('encode_message', ctx, changed)), state)


def tiny():
    ctx = context(1)
    message = prepare(ctx, 'a', ((Line(F(1), F(0)),),))
    return ctx, message, call('encode_message', ctx, message)


def all_truncated_prefixes():
    ctx, _, packet = tiny()
    for stop in range(len(packet)):
        reject(lambda stop=stop: call('decode_message', ctx, packet[:stop]))
        COUNTS['truncated_prefixes'] += 1
    assert call('decode_message', ctx, packet)
    return {'proper_prefixes': len(packet)}


def framing_and_context():
    ctx, _, packet = tiny()
    mutations = [b'FAIL' + packet[4:], packet[:4] + b'\x00' + packet[5:],
                 packet[:5] + bytes((packet[5] ^ 1,)) + packet[6:], packet + b'\x00']
    for value in mutations:
        reject(lambda value=value: call('decode_message', ctx, value))
    reject(lambda: call('decode_message', ctx, bytearray(packet)))
    for alternate in (replace(ctx, domain=(F(0), F(2))), replace(ctx, rows=(1,)),
                      replace(ctx, budget=replace(ctx.budget, max_work_units=4999999))):
        reject(lambda alternate=alternate: call('decode_message', alternate, packet))
    return {'mutated_frames': len(mutations), 'context_variants': 3}


def integer_and_fraction_syntax():
    ctx, message, packet = tiny()
    prefix = packet[:-4]
    assert packet[-4:] == b'\x02\x01\x00\x01'
    bad = [prefix + b'\x82\x00\x01\x00\x01', prefix + b'\x02\x00\x00\x01',
           prefix + b'\x04\x02\x00\x01', prefix + b'\x00\x02\x00\x01',
           packet[:37] + b'\x81\x00' + packet[38:]]
    for value in bad:
        reject(lambda value=value: call('decode_message', ctx, value))
    limited = replace(ctx, budget=replace(ctx.budget, max_fraction_bits=8))
    sample = Addition(limited, message.tag, message.origin, message.raw_sha256, message.columns)
    p = reference_packet(sample)
    reject(lambda: call('decode_message', limited, p[:-4] + reference_uint(2 << 8) + b'\x01\x00\x01'))
    reject(lambda: call('decode_message', limited, p[:-4] + b'\x80\x80\x80'))
    return {'noncanonical_integer_or_fraction_controls': 7}


def column_counts_and_caps():
    ctx, _, packet = tiny()
    at = len(packet) - 6
    assert packet[at:at + 2] == b'\x01\x01'
    reject(lambda: call('decode_message', ctx, packet[:at] + b'\x00' + packet[at + 1:]))
    reject(lambda: call('decode_message', ctx, packet[:at] + b'\x02' + packet[at + 1:]))
    reject(lambda: call('decode_message', ctx, packet[:at + 1] + b'\x00' + packet[at + 2:]))
    reject(lambda: call('decode_message', ctx, packet[:at + 1] + reference_uint(129) + packet[at + 2:]))


def noncanonical_active_lists():
    ctx = context(1)
    message = prepare(ctx, 'a', ((Line(F(1), F(-1)), Line(F(0), F(1))),))
    lines = [(s.alpha, s.beta) for s in message.columns[0]]
    for changed in (list(reversed(lines)), [lines[0], lines[0], lines[1]],
                    [lines[0], (F(-10), F(0)), lines[1]],
                    [lines[0], (F(1, 2), F(0)), lines[1]]):
        reject(lambda changed=changed: call('decode_message', ctx, reference_packet(message, [changed])))
    singleton = context(1, (F(2), F(2)))
    m = prepare(singleton, 's', ((Line(F(1), F(0)),),))
    reject(lambda: call('decode_message', singleton, reference_packet(m, [[(F(-3), F(2))]])))


def encode_rejections():
    ctx, message, _ = tiny()
    reject(lambda: call('encode_message', ctx, replace(message, raw_sha256='F' * 64)))
    reject(lambda: call('encode_message', ctx, replace(message, tag='')))
    reject(lambda: call('encode_message', ctx, replace(message, origin='not allowed')))
    bad_segment = Segment(F(0), F(1), 1, F(0))
    reject(lambda: call('encode_message', ctx, replace(message, columns=((bad_segment,),))))
    reject(lambda: call('encode_message', ctx, {'kind': 'remove'}))


def late_failure_atomicity():
    ctx = context(2)
    message = prepare(ctx, 'late', ((Line(F(1), F(0)),), (Line(F(2), F(0)),)))
    packet = call('encode_message', ctx, message)
    state = baseline('empty', ctx)
    reject(lambda: call('apply_packet', state, packet[:-1] + b'\x00'), state)
    trace = TRACES[-1]
    assert trace['decode']['work']['binary_column_read_completed'] == 1
    assert trace['ledger_apply'] == {} and trace['completed'] is False
    reject(lambda: call('apply_packet', object(), packet))


def budgets_and_trace():
    ctx = context(1, budget=replace(Budget(), max_payload_bytes=40))
    message = Removal(ctx, 'long-tag-10')
    reject(lambda: call('encode_message', ctx, message))
    reject(lambda: call('decode_message', ctx, reference_packet(message)))
    work_limited = context(1, budget=replace(Budget(), max_work_units=1))
    reject(lambda: call('encode_message', work_limited, Removal(work_limited, 'a')))
    assert TRACES[-1]['work']['units_attempted'] > work_limited.budget.max_work_units
    existing = {'prior': 'preserve'}
    COUNTS['codec_api_attempted'] += 1
    reject(lambda: codec.decode_message(context(1), b'', trace=existing))
    assert existing == {'prior': 'preserve'}
    TRACES.append({'api': 'binary_decode_message', 'status': 'preentry_rejected_trace_reuse',
                   'caller_trace_unchanged': True})


def main():
    start, cpu = time.perf_counter(), time.process_time()
    for name, fn in (
        ('fixed_domains_ties_and_singleton_roundtrip', fixed_domains),
        ('seeded_direct_max_and_independent_wire_oracles', seeded_oracle),
        ('large_and_non_dyadic_rationals', large_rationals),
        ('replay_order_withdrawal_and_hidden_batch_restoration', history_semantics),
        ('same_tag_raw_digest_and_payload_conflict_preserved', conflicting_raw_identity),
        ('all_proper_prefixes_rejected', all_truncated_prefixes),
        ('magic_kind_trailing_and_fixed_context_rejections', framing_and_context),
        ('minimal_varints_reduced_fractions_and_bit_caps', integer_and_fraction_syntax),
        ('fixed_column_and_active_line_caps', column_counts_and_caps),
        ('noncanonical_hidden_duplicate_reordered_tie_singleton_lines', noncanonical_active_lists),
        ('encoder_rejects_invalid_original_message', encode_rejections),
        ('late_column_failure_preserves_entire_original_state', late_failure_atomicity),
        ('payload_work_caps_and_trace_preservation', budgets_and_trace)):
        case(name, fn)
    from qualification_cli_tests import real_cli_controls
    case('real_local_encode_decode_and_rejection_CLIs', real_cli_controls)
    result = {'schema': 'hepta.affine-envelope.binary-qualification.v1',
              'status': 'passed' if COUNTS['cases_failed'] == 0 else 'failed',
              'counts': COUNTS, 'cases': CASES, 'traces': TRACES,
              'call_timings': TIMINGS, 'message_sizes': SIZES,
              'inner_self_cpu_seconds': time.process_time() - cpu,
              'inner_wall_seconds': time.perf_counter() - start,
              'scope': 'One bounded synthetic run; no real messages, arrays, models, or network.'}
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
