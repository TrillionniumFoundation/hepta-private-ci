"""Bounded exact arithmetic and explicit identities for one affine lift."""
from fractions import Fraction
from hashlib import sha256

VERSION = 'exact-affine-lift-v1'
MAX_D, MAX_M, MAX_K, MAX_BLOCKS = 128, 44, 3, 16
INPUT_BITS, BIT_CAP, WORK_CAP = 2048, 32768, 1500000
INPUT_HASH_BYTE_CAP = 8 * 1024 * 1024


class LiftError(ValueError):
    pass


def need(condition, code):
    if not condition:
        raise LiftError(code)


def digest(raw):
    return sha256(raw).hexdigest()


def begin_trace(trace):
    if trace is None:
        trace = {}
    need(type(trace) is dict and not trace, 'EMPTY_EXACT_TRACE_REQUIRED')
    trace.update(schema='pft.exact-affine.trace.v1', attempted=1, completed=0,
                 status='entered', stage='input', counts={}, stages={},
                 work_attempted=0, work_admitted=0, work_returned=0,
                 work_validated=0, work_cap=WORK_CAP, bit_cap=BIT_CAP,
                 input_bits=INPUT_BITS, max_returned_fraction_bits=0,
                 input_hash_bytes=0, stored_decode_attempted=0,
                 stored_decode_returned=0, stored_decode_validated=0)
    return trace


class Work:
    def __init__(self, trace):
        self.trace = trace

    def start(self, name):
        t = self.trace
        record = t['counts'].setdefault(name, {'attempted': 0, 'returned': 0, 'validated': 0})
        record['attempted'] += 1
        t['work_attempted'] += 1
        need(t['work_admitted'] < WORK_CAP, 'WORK_CAP')
        t['work_admitted'] += 1
        return record

    def finish(self, record, value, cap=BIT_CAP):
        record['returned'] += 1
        self.trace['work_returned'] += 1
        if type(value) is Fraction:
            bits = max(value.numerator.bit_length(), value.denominator.bit_length())
            self.trace['max_returned_fraction_bits'] = max(
                self.trace['max_returned_fraction_bits'], bits)
            need(bits <= cap, 'INPUT_BIT_CAP' if cap == INPUT_BITS else 'RESULT_BIT_CAP')
        else:
            need(type(value) is bool, 'INTERNAL_VALUE_TYPE')
        record['validated'] += 1
        self.trace['work_validated'] += 1
        return value

    def scalar(self, value):
        record = self.start('input_scalar')
        if type(value) is Fraction:
            result = value
        elif type(value) is int:
            need(value.bit_length() <= INPUT_BITS, 'INPUT_BIT_CAP')
            result = Fraction(value)
        elif (type(value) is tuple and len(value) == 3 and
              type(value[0]) is str and value[0] == 'dyadic'):
            mantissa, exponent = value[1:]
            need(type(mantissa) is int and type(exponent) is int, 'EXACT_DYADIC_FIELDS')
            need(mantissa.bit_length() <= INPUT_BITS and abs(exponent) <= INPUT_BITS,
                 'DYADIC_INPUT_CAP')
            result = (Fraction(mantissa << exponent) if exponent >= 0
                      else Fraction(mantissa, 1 << -exponent))
        else:
            raise LiftError('EXACT_SCALAR_REQUIRED')
        return self.finish(record, result, INPUT_BITS)

    def add(self, a, b):
        record = self.start('add')
        return self.finish(record, a + b)

    def sub(self, a, b):
        record = self.start('sub')
        return self.finish(record, a - b)

    def mul(self, a, b):
        record = self.start('mul')
        return self.finish(record, a * b)

    def div(self, a, b):
        record = self.start('div')
        need(b != 0, 'DIVISION_BY_ZERO')
        return self.finish(record, a / b)

    def eq(self, a, b):
        record = self.start('eq')
        return self.finish(record, a == b)

    def le(self, a, b):
        record = self.start('le')
        return self.finish(record, a <= b)

    def stage(self, name):
        need(name not in self.trace['stages'], 'REPEATED_INTERNAL_STAGE')
        self.trace['stage'] = name
        self.trace['stages'][name] = {'attempted': 1, 'completed': 0}

    def complete(self, name):
        self.trace['stages'][name]['completed'] = 1


def matrix(value, rows, columns, work, name):
    need(type(value) in (list, tuple) and len(value) == rows, name + '_ROWS')
    result = []
    for row in value:
        need(type(row) in (list, tuple) and len(row) == columns, name + '_COLUMNS')
        result.append(tuple(work.scalar(x) for x in row))
    return tuple(result)


def sha_shape(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def context(binding, d, m, k, stored, trace):
    fields = {'schema', 'version', 'axis', 'metric', 'input_role', 'parent_sha256',
              'features_sha256', 'protection_sha256', 'objective_sha256',
              'constraint_order_sha256', 'problem_sha256', 'head_row_ids',
              'protected_count', 'target_count', 'physical_blocks',
              'stored_f32_sha256', 'stored_lineage_sha256'}
    need(type(binding) is dict and all(type(key) is str for key in binding) and
         set(binding) == fields, 'CONTEXT_FIELDS')
    need(all(type(binding[name]) is str for name in
             ('schema', 'version', 'axis', 'metric', 'input_role')), 'CONTEXT_STATIC_FIELDS')
    need(binding['schema'] == 'pft.exact-affine.context.v1' and binding['version'] == VERSION,
         'CONTEXT_VERSION')
    need(binding['axis'] == 'physical_parameter_coordinates' and
         binding['metric'] == 'euclidean_mu1', 'CONTEXT_AXIS_OR_METRIC')
    need(binding['input_role'] in ('synthetic', 'provided_exact_values'), 'INPUT_ROLE')
    for name in ('parent_sha256', 'features_sha256', 'protection_sha256',
                 'objective_sha256', 'constraint_order_sha256', 'problem_sha256'):
        need(sha_shape(binding[name]), 'CONTEXT_SOURCE_SHA')
    ids = binding['head_row_ids']
    need(type(ids) in (list, tuple) and len(ids) == k and
         all(type(x) is int and 0 <= x < 50304 for x in ids) and
         list(ids) == sorted(set(ids)), 'HEAD_ROW_IDS')
    protected, targets = binding['protected_count'], binding['target_count']
    need(type(protected) is int and type(targets) is int and
         0 <= protected <= 32 and 0 <= targets <= 12 and protected + targets == m,
         'CONSTRAINT_COUNTS')
    blocks = binding['physical_blocks']
    need(type(blocks) in (list, tuple) and 1 <= len(blocks) <= MAX_BLOCKS, 'BLOCK_COUNT')
    cursor, admitted = 0, []
    for item in blocks:
        need(type(item) in (list, tuple) and len(item) == 2 and
             all(type(x) is int for x in item), 'BLOCK_FIELDS')
        first, end = item
        need(first == cursor and first < end <= d, 'BLOCK_EXACT_COVER')
        admitted.append((first, end))
        cursor = end
    need(cursor == d, 'BLOCK_EXACT_COVER')
    if stored is None:
        need(binding['stored_f32_sha256'] is None and binding['stored_lineage_sha256'] is None,
             'UNEXPECTED_STORED_PIN')
    else:
        need(type(stored) is bytes and len(stored) == 4 * k * d, 'STORED_F32_EXTENT')
        need(sha_shape(binding['stored_f32_sha256']) and
             sha_shape(binding['stored_lineage_sha256']), 'STORED_PIN_SHAPE')
        trace['stored_hash_attempted'] = 1
        observed = digest(stored)
        trace.update(stored_hash_returned=1, stored_hash_bytes=len(stored))
        need(observed == binding['stored_f32_sha256'], 'STORED_F32_SHA')
        trace['stored_hash_validated'] = 1
    return tuple(admitted)


def problem_digest(K, P, B, Y, dual, trace):
    trace['input_hash_attempted'] = 1
    hasher = sha256()
    def feed(raw):
        need(trace['input_hash_bytes'] + len(raw) <= INPUT_HASH_BYTE_CAP, 'INPUT_HASH_BYTE_CAP')
        hasher.update(raw)
        trace['input_hash_bytes'] += len(raw)
    feed(b'pft.exact-affine.problem.v1\n')
    for name, value in (('K', K), ('P', P), ('B', B), ('Y', Y), ('dual', dual)):
        if value is None:
            feed((name + ':none\n').encode('ascii'))
            continue
        feed((name + ':' + str(len(value)) + ':' + str(len(value[0])) + '\n').encode('ascii'))
        for row in value:
            for scalar in row:
                feed((format(scalar.numerator, 'x') + '/' +
                      format(scalar.denominator, 'x') + '\n').encode('ascii'))
    result = hasher.hexdigest()
    trace['input_hash_returned'] = 1
    return result


def decode_stored_f32(raw, k, d, work):
    need(type(raw) is bytes and len(raw) == 4 * k * d, 'STORED_F32_EXTENT')
    result, cursor = [], 0
    t = work.trace
    for unused_row in range(k):
        row = []
        for unused_column in range(d):
            t['stored_decode_attempted'] += 1
            word = int.from_bytes(raw[cursor:cursor + 4], 'little')
            cursor += 4
            t['stored_decode_returned'] += 1
            sign, exponent, mantissa = word >> 31, (word >> 23) & 255, word & 0x7fffff
            need(exponent != 255, 'NONFINITE_STORED_F32')
            units = mantissa if exponent == 0 else ((1 << 23) | mantissa) << (exponent - 1)
            if sign:
                units = -units
            record = work.start('stored_fraction')
            value = work.finish(record, Fraction(units, 1 << 149))
            row.append(value)
            if word == 0x80000000:
                t['stored_negative_zero_words'] = t.get('stored_negative_zero_words', 0) + 1
            t['stored_decode_validated'] += 1
        result.append(tuple(row))
    return tuple(result)
