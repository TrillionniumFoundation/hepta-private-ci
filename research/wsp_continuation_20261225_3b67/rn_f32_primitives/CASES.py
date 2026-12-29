"""Predeclared, label-free primitive cases. Importing performs no qualification."""
import struct

EDGE_WORDS = (
    0x00000000, 0x80000000, 0x00000001, 0x80000001,
    0x007fffff, 0x00800000,
    0x3f800000, 0xbf800000, 0x3f800001, 0x33800000,
    0x3f000000, 0x7f7fffff,
)
NONFINITE_WORDS = (0x7f800000, 0xff800000, 0x7fc00000, 0x7f800001, 0xffc00001)
EXTRA_PAIRS = (
    (0x3f800001, 0x3fc00000), (0x3f800001, 0xbfc00000),
    (0xbf800001, 0x3fc00000), (0x7f7fffff, 0xff7fffff),
    (0xff7fffff, 0xff7fffff), (0x3f800000, 0xb3800000),
    (0x7f7fffff, 0x72800000), (0x7f7fffff, 0x73000000),
    (0x7f7fffff, 0x72ffffff), (0xff7fffff, 0xf3000000),
    (0x80000001, 0x3f000000), (0x00800000, 0x3f7fffff),
)


def scalar_cases(function, seed):
    cases = []
    for left_index, left in enumerate(EDGE_WORDS):
        for right_index, right in enumerate(EDGE_WORDS):
            cases.append({'id': f'{function}:edge:{left_index}:{right_index}',
                          'function': function, 'arguments': [left, right]})
    for index, word in enumerate(NONFINITE_WORDS):
        for partner in (0, 0x3f800000):
            for swap in (False, True):
                pair = [partner, word] if swap else [word, partner]
                cases.append({'id': f'{function}:nonfinite:{index}:{partner}:{int(swap)}',
                              'function': function, 'arguments': pair})
    for index, pair in enumerate(EXTRA_PAIRS):
        cases.append({'id': f'{function}:extra_boundary:{index}',
                      'function': function, 'arguments': list(pair)})
    state = seed
    for index in range(58):
        pair = []
        for _ in range(2):
            state = (1664525 * state + 1013904223) & 0xffffffff
            word = state
            if (word >> 23) & 255 == 255:
                word ^= 1 << 23
            pair.append(word)
        cases.append({'id': f'{function}:fixed_lcg:{index}',
                      'function': function, 'arguments': pair})
    assert len(cases) == 234
    return cases


def dot_cases():
    positive_one, negative_one = 0x3f800000, 0xbf800000
    zeros, ones = [0] * 64, [positive_one] * 64
    vectors = [
        ('all_positive_zero', zeros, zeros),
        ('alternating_unit_cancellation', [positive_one, negative_one] * 32, ones),
        ('subnormal_half_tie_to_zero', [1] * 64, [0x3f000000] * 64),
        ('subnormal_one_and_half_tie_to_even', [1] * 64, [0x3fc00000] * 64),
        ('finite_maximum_cancellation', [0x7f7fffff, 0xff7fffff] + [0] * 62, ones),
        ('overflow_before_mathematical_cancellation', [0x7f7fffff, 0x7f7fffff, 0xff7fffff] + [0] * 61, ones),
        ('tiny_terms_lost_by_declared_order', [positive_one, 1, negative_one, 1] * 16, ones),
        ('nonfinite_last_term', [0] * 63 + [0x7fc00000], ones),
        ('separate_multiply_add_not_fma', [negative_one, 0x3f800001] + [0] * 62,
         [positive_one, 0x3f7ffffe] + [0] * 62),
    ]
    result = []
    for name, left, right in vectors:
        assert len(left) == len(right) == 64
        raw = b''.join(struct.pack('<I', word) for word in left + right)
        result.append({'id': 'f32_dot64_rne:' + name, 'function': 'f32_dot64_rne',
                       'arguments': [{'bytes_hex': raw.hex()}, {'bytes_hex': 'a5a5a5a5'}]})
    for length in (511, 513):
        result.append({'id': f'f32_dot64_rne:bad_extent:{length}', 'function': 'f32_dot64_rne',
                       'arguments': [{'bytes_hex': bytes(length).hex()}, {'bytes_hex': 'a5a5a5a5'}]})
    for length in (3, 5):
        result.append({'id': f'f32_dot64_rne:bad_output_extent:{length}', 'function': 'f32_dot64_rne',
                       'arguments': [{'bytes_hex': bytes(512).hex()}, {'bytes_hex': (b'\xa5' * length).hex()}]})
    assert len(result) == 13
    return result


def grouped_cases():
    return {
        'add': scalar_cases('f32_add_rne', 0x3b67c274),
        'multiply': scalar_cases('f32_mul_rne', 0x3b67c275),
        'dot64': dot_cases(),
    }
