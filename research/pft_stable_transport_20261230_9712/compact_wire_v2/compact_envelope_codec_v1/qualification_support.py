"""Independent tiny wire and direct maximum oracles; synthetic input only."""
from dataclasses import asdict, replace
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import random
import time
import compact_codec as codec
from affine_exact import Budget, Line, Rejected
from ledger_model import Context, Addition, Removal, IDENTITY_KEYS, state_digest
from envelope_ledger import prepare_batch, apply, empty

ROOT = Path(__file__).resolve().parent
CASES, TRACES, TIMINGS, SIZES = [], [], [], []
COUNTS = {'cases_attempted': 0, 'cases_passed': 0, 'cases_failed': 0,
          'codec_api_attempted': 0, 'codec_api_completed': 0, 'expected_rejections': 0,
          'prepare_calls_attempted': 0, 'prepare_calls_completed': 0,
          'baseline_ledger_calls_attempted': 0, 'baseline_ledger_calls_completed': 0,
          'direct_max_points': 0, 'truncated_prefixes': 0,
          'real_CLI_calls': 0, 'real_CLI_completed': 0, 'real_CLI_successes': 0,
          'actual_NPZ_reads': 0, 'actual_private_message_reads': 0,
          'candidate_constructions': 0, 'model_forwards': 0, 'network_experiments': 0}


def context(columns=2, domain=(F(0), F(1)), budget=None):
    ids = tuple((key, hashlib.sha256(('synthetic:' + key).encode()).hexdigest()) for key in sorted(IDENTITY_KEYS))
    return Context(ids, tuple(range(columns)), domain, Budget() if budget is None else budget)


def call(name, *args):
    trace = {}
    TRACES.append(trace)
    COUNTS['codec_api_attempted'] += 1
    start, cpu = time.perf_counter(), time.process_time()
    row = {'api': name, 'completed': False}
    TIMINGS.append(row)
    try:
        result = getattr(codec, name)(*args, trace=trace)
        COUNTS['codec_api_completed'] += 1
        row['completed'] = True
        return result
    finally:
        row.update(wall_seconds=time.perf_counter() - start, self_cpu_seconds=time.process_time() - cpu)


def prepare(ctx, tag, columns):
    COUNTS['prepare_calls_attempted'] += 1
    trace = {}
    TRACES.append(trace)
    result = prepare_batch(ctx, tag, 'synthetic-origin', tuple(tuple(x) for x in columns), trace=trace)
    COUNTS['prepare_calls_completed'] += 1
    return result


def baseline(name, *args):
    COUNTS['baseline_ledger_calls_attempted'] += 1
    trace = {}
    TRACES.append(trace)
    result = {'empty': empty, 'apply': apply}[name](*args, trace=trace)
    COUNTS['baseline_ledger_calls_completed'] += 1
    return result


def reject(fn, original_state=None):
    before = state_digest(original_state) if original_state is not None else None
    try:
        fn()
    except (Rejected, ValueError, TypeError):
        COUNTS['expected_rejections'] += 1
        if original_state is not None:
            assert state_digest(original_state) == before
        return
    raise AssertionError('expected rejection absent')


def case(name, fn):
    COUNTS['cases_attempted'] += 1
    try:
        detail = fn()
        CASES.append({'name': name, 'status': 'passed', 'detail': detail})
        COUNTS['cases_passed'] += 1
    except BaseException as error:
        CASES.append({'name': name, 'status': 'failed', 'error_type': type(error).__name__, 'error': str(error)})
        COUNTS['cases_failed'] += 1


def reference_uint(value):
    pieces = []
    while value >= 128:
        value, digit = divmod(value, 128)
        pieces.append(digit + 128)
    return bytes(pieces + [value])


def reference_fraction(q):
    n = q.numerator
    return reference_uint(2 * n if n >= 0 else 1 + 2 * (-n - 1)) + reference_uint(q.denominator)


def reference_context(ctx):
    obj = {'identities': dict(ctx.identities), 'rows': list(ctx.rows),
           'domain': [[str(x.numerator), str(x.denominator)] for x in ctx.domain],
           'budget': asdict(ctx.budget)}
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')


def reference_header(ctx, tag='a', kind=1):
    raw = tag.encode('ascii')
    return b'HAC1' + bytes((kind,)) + hashlib.sha256(reference_context(ctx)).digest() + reference_uint(len(raw)) + raw


def reference_packet(message, column_lines=None):
    if type(message) is Removal:
        return reference_header(message.context, message.tag, 2)
    raw = message.origin.encode('ascii')
    body = reference_header(message.context, message.tag) + reference_uint(len(raw)) + raw + bytes.fromhex(message.raw_sha256)
    lines = column_lines if column_lines is not None else [[(s.alpha, s.beta) for s in col] for col in message.columns]
    body += reference_uint(len(lines))
    for col in lines:
        body += reference_uint(len(col))
        for alpha, beta in col:
            body += reference_fraction(alpha) + reference_fraction(beta)
    return body


def compare_oracle(ctx, raw_columns, decoded):
    for raw, recovered in zip(raw_columns, decoded.columns):
        lines = [(F(0), F(0))] + [(x.alpha, x.beta) for x in raw]
        points = set(ctx.domain)
        for i, (alpha, beta) in enumerate(lines):
            for alpha2, beta2 in lines[i + 1:]:
                if beta != beta2:
                    x = (alpha2 - alpha) / (beta - beta2)
                    if ctx.domain[0] <= x <= ctx.domain[1]:
                        points.add(x)
        ordered = sorted(points)
        points |= {(x + y) / 2 for x, y in zip(ordered, ordered[1:])}
        for x in points:
            expected = max(alpha + beta * x for alpha, beta in lines)
            found = [s.alpha + s.beta * x for s in recovered if s.start <= x <= s.end]
            assert found and all(value == expected for value in found)
            COUNTS['direct_max_points'] += 1


def roundtrip(ctx, message, raw_columns=None):
    from ledger_model import canonical_json, message_wire
    packet = call('encode_message', ctx, message)
    assert packet == reference_packet(message)
    result = call('decode_message', ctx, packet)
    assert result == message and call('encode_message', ctx, result) == packet
    if raw_columns is not None:
        compare_oracle(ctx, raw_columns, result)
    SIZES.append({'columns': len(ctx.rows), 'kind': type(message).__name__,
                  'binary_bytes': len(packet), 'original_JSON_bytes': len(canonical_json(message_wire(message))),
                  'one_context_bootstrap_bytes': len(reference_context(ctx))})
    return packet
