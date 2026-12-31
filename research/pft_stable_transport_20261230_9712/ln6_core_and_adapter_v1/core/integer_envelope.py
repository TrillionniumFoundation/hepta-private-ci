"""Fixed six-pair ideal-LayerNorm envelope; standard-library integer arithmetic.

The four parameter buffers cannot establish body/outside invariance. The scope
record is a required external assertion, not verification of its evidence.
"""
from hashlib import sha256
from math import isqrt
import json

VERSION = 'pft.ln6.core.v1'
BINDING_SCHEMA = 'pft.ln6.binding.v1'
NAMES = ('parent_rows_f32', 'candidate_rows_f32', 'gamma_f32', 'beta_f32')
LENGTHS = (1536, 1536, 512, 512)
LINEAGE_KEYS = ('parent_sha256', 'candidate_sha256',
                'gamma_beta_source_sha256', 'invariance_evidence_sha256')
SCOPE = {
    'semantics': 'ideal-real-layernorm-exact-softmax',
    'hidden_dimension': 128,
    'edited_rows': [0, 2502, 4797],
    'vocabulary_size': 50304,
    'outside_rows': 50301,
    'all_outside_rows_unchanged': True,
    'body_unchanged': True,
    'head_bias_unchanged': True,
    'layernorm': 'diagonal-affine-centered-variance-divisor-d',
    'layernorm_epsilon': 'strictly_positive',
    'temperature': '1',
}
MAJOR_LEDGER = {
    'decoded_values': 1024, 'subtractions': 1158,
    'multiplications': 2323, 'additions': 2322,
    'scale_shifts': 6, 'isqrt_calls': 6, 'max_comparisons': 10,
    'pairs': 6,
}


class EnvelopeError(ValueError):
    pass


def _require(condition, code):
    if not condition:
        raise EnvelopeError(code)


def _keys(value, names):
    return (type(value) is dict and len(value) == len(names)
            and all(type(k) is str for k in value) and set(value) == set(names))


def _same_literal(value, expected):
    if type(value) is not type(expected):
        return False
    if type(expected) is dict:
        return (_keys(value, expected)
                and all(_same_literal(value[k], expected[k]) for k in expected))
    if type(expected) is list:
        return (len(value) == len(expected)
                and all(_same_literal(a, b) for a, b in zip(value, expected)))
    return value == expected


def _sha(value):
    return (type(value) is str and len(value) == 64
            and all(c in '0123456789abcdef' for c in value))


def _binding(binding):
    _require(_keys(binding, ('schema', 'core_version', 'word_format',
                            'scope', 'lineage', 'inputs')), 'BINDING_KEYS')
    _require(type(binding['schema']) is str and binding['schema'] == BINDING_SCHEMA,
             'BINDING_SCHEMA')
    _require(type(binding['core_version']) is str and binding['core_version'] == VERSION,
             'CORE_VERSION')
    _require(type(binding['word_format']) is str
             and binding['word_format'] == 'ieee754-binary32-little-endian', 'WORD_FORMAT')
    _require(_same_literal(binding['scope'], SCOPE), 'SCOPE')
    _require(_keys(binding['lineage'], LINEAGE_KEYS)
             and all(_sha(binding['lineage'][k]) for k in LINEAGE_KEYS), 'LINEAGE')
    _require(_keys(binding['inputs'], NAMES), 'INPUT_BINDING_KEYS')
    for name, size in zip(NAMES, LENGTHS):
        item = binding['inputs'][name]
        _require(_keys(item, ('bytes', 'sha256')) and type(item['bytes']) is int
                 and item['bytes'] == size and _sha(item['sha256']), 'INPUT_BINDING')
    raw = json.dumps(binding, sort_keys=True, separators=(',', ':'),
                     ensure_ascii=True, allow_nan=False).encode('ascii')
    _require(len(raw) <= 4096, 'BINDING_BYTE_CAP')
    return sha256(raw).hexdigest(), len(raw)


class _Work:
    def __init__(self, trace):
        self.trace = trace
        self.attempted = {k: 0 for k in MAJOR_LEDGER}
        self.completed = {k: 0 for k in MAJOR_LEDGER}
        trace['major_attempted'] = self.attempted
        trace['major_completed'] = self.completed
        trace['max_magnitude_bits'] = 0
        trace['integer_range_checks'] = 0

    def checked(self, value, bits):
        self.trace['integer_range_checks'] += 1
        width = value.bit_length()
        self.trace['max_magnitude_bits'] = max(self.trace['max_magnitude_bits'], width)
        _require(width <= bits <= 1128, 'INTEGER_BIT_BOUND')
        return value

    def binary(self, name, a, b, bits):
        self.attempted[name] += 1
        if name == 'additions':
            value = a + b
        elif name == 'subtractions':
            value = a - b
        elif name == 'multiplications':
            value = a * b
        elif name == 'scale_shifts':
            _require(b == 7, 'SCALE_SHIFT')
            value = a << b
        else:
            raise EnvelopeError('INTERNAL_OPERATION')
        value = self.checked(value, bits)
        self.completed[name] += 1
        return value

    def maximum(self, a, b):
        self.attempted['max_comparisons'] += 1
        value = a if a >= b else b
        self.completed['max_comparisons'] += 1
        return value

    def root(self, c):
        self.attempted['isqrt_calls'] += 1
        q = self.checked(isqrt(c), 563)
        self.completed['isqrt_calls'] += 1
        return q

    def decode(self, raw):
        values = []
        for offset in range(0, len(raw), 4):
            self.attempted['decoded_values'] += 1
            word = int.from_bytes(raw[offset:offset + 4], 'little')
            exponent = (word >> 23) & 255
            mantissa = word & 0x7fffff
            _require(exponent != 255, 'NONFINITE_F32')
            magnitude = (mantissa if exponent == 0 else
                         ((1 << 23) + mantissa) << (exponent - 1))
            value = -magnitude if word >> 31 else magnitude
            values.append(self.checked(value, 277))
            self.completed['decoded_values'] += 1
        return values


def _pairs(delta, gamma, beta, work, trace):
    labels = ('outside', 'row:0', 'row:2502', 'row:4797')
    records = []
    trace['pair_witnesses'] = records
    lower = upper = None
    for left in range(4):
        for right in range(left + 1, 4):
            work.attempted['pairs'] += 1
            a = s = squares = 0
            for coordinate in range(128):
                u = work.binary('subtractions', delta[left][coordinate],
                                delta[right][coordinate], 279)
                ab = work.binary('multiplications', u, beta[coordinate], 556)
                t = work.binary('multiplications', u, gamma[coordinate], 556)
                t2 = work.binary('multiplications', t, t, 1112)
                a = work.binary('additions', a, ab, 563)
                s = work.binary('additions', s, t, 563)
                squares = work.binary('additions', squares, t2, 1119)
            scaled = work.binary('scale_shifts', squares, 7, 1126)
            s2 = work.binary('multiplications', s, s, 1126)
            c = work.binary('subtractions', scaled, s2, 1126)
            _require(c >= 0, 'NEGATIVE_C')
            q = work.root(c)
            successor = work.binary('additions', q, 1, 564)
            q2 = work.binary('multiplications', q, q, 1126)
            successor2 = work.binary('multiplications', successor, successor, 1127)
            _require(q2 <= c < successor2, 'ISQRT_INTERVAL')
            exact = q2 == c
            lo = work.binary('additions', abs(a), q, 564)
            hi = work.binary('additions', abs(a), q if exact else successor, 564)
            if lower is None:
                lower, upper = lo, hi
            else:
                lower = work.maximum(lower, lo)
                upper = work.maximum(upper, hi)
            records.append({'left': labels[left], 'right': labels[right],
                            'A': a, 'C': c, 'q': q, 'q_squared': q2,
                            'successor_squared': successor2, 'perfect_square': exact,
                            'lower_numerator': lo, 'upper_numerator': hi})
            work.completed['pairs'] += 1
    return lower, upper, records


def bound_three_row_head(parent_rows_f32, candidate_rows_f32, gamma_f32,
                         beta_f32, binding, trace=None):
    """Return integer witness conditional on externally justified fixed scope.

    No I/O, model, NumPy/Torch, candidate construction, or floating point.
    A caller-owned trace must be an empty exact dict; nonempty traces are untouched.
    """
    if trace is None:
        trace = {}
    _require(type(trace) is dict and not trace, 'TRACE_MUST_BE_EMPTY_DICT')
    trace.update(schema='pft.ln6.trace.v1', attempted=1, returned=0, status='entered',
                 stage='binding', input_hash_attempted=0, input_hash_completed=0,
                 input_bytes_hashed=0, binding_bytes_hashed=0)
    try:
        work = _Work(trace)
        binding_sha, binding_bytes = _binding(binding)
        trace['binding_bytes_hashed'] = binding_bytes
        buffers = (parent_rows_f32, candidate_rows_f32, gamma_f32, beta_f32)
        trace['stage'] = 'input_bytes'
        for name, raw, size in zip(NAMES, buffers, LENGTHS):
            _require(type(raw) is bytes and len(raw) == size, 'INPUT_BYTES_OR_LENGTH')
            trace['input_hash_attempted'] += 1
            digest = sha256(raw).hexdigest()
            trace['input_bytes_hashed'] += len(raw)
            _require(digest == binding['inputs'][name]['sha256'], 'INPUT_SHA256')
            trace['input_hash_completed'] += 1
        trace['stage'] = 'decode'
        parent, candidate, gamma, beta = [work.decode(raw) for raw in buffers]
        trace['stage'] = 'exact_row_differences'
        delta = [[0] * 128]
        for row in range(3):
            delta.append([work.binary('subtractions', candidate[row * 128 + i],
                                      parent[row * 128 + i], 278) for i in range(128)])
        trace['stage'] = 'six_pairs'
        lower, upper, records = _pairs(delta, gamma, beta, work, trace)
        _require(0 <= upper - lower <= 1, 'MAX_ENVELOPE_INTERVAL')
        kl_numerator = work.binary('multiplications', upper, upper, 1128)
        _require(work.completed == MAJOR_LEDGER and work.attempted == MAJOR_LEDGER,
                 'MAJOR_LEDGER_MISMATCH')
        result = {'schema': 'pft.ln6.result.v1', 'core_version': VERSION,
                  'binding_sha256': binding_sha, 'pairs': records,
                  'M': {'lower_numerator': lower, 'upper_numerator': upper,
                        'denominator_power_of_two': 298},
                  'KL_upper': {'numerator': kl_numerator,
                               'denominator_power_of_two': 599},
                  'temperature': '1', 'scope_evidence_verified_by_core': False,
                  'native_population_KL_guarantee': False, 'trace': trace}
        trace.update(status='completed', returned=1, stage='returned')
        return result
    except Exception as error:
        trace.update(status='failed', returned=0, error_type=type(error).__name__,
                     error_code=str(error))
        raise
