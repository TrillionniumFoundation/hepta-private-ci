"""Frozen synthetic binary64 menu; no model, labels, entropy or oracle imports.

Importing only defines constants/functions. grouped_cases() is called exactly
once by the separately authorized qualification. All HIA arguments are bytes.
"""
SIGN = 1 << 63
MASK64 = (1 << 64) - 1
MAX_FINITE = 0x7fefffffffffffff
MIN_NORMAL = 0x0010000000000000
MAX_SUBNORMAL = MIN_NORMAL - 1
ONE = 0x3ff0000000000000
HALF = 0x3fe0000000000000
TWO = 0x4000000000000000
NEG_ONE = SIGN | ONE
MARKER = bytes.fromhex('a55ac33c969669a5')
NONFINITE_WORDS = (
    0x7ff0000000000000, 0xfff0000000000000,
    0x7ff8000000000001, 0x7ff8000000000002,
    0x7ff0000000000001, 0xfff8000000000042,
)


def power_word(exponent):
    if type(exponent) is not int or not -1074 <= exponent <= 1023:
        raise ValueError('frozen finite power exponent required')
    if exponent >= -1022:
        return (exponent + 1023) << 52
    return 1 << (exponent + 1074)


def words_bytes(words):
    if any(type(word) is not int or not 0 <= word < 1 << 64 for word in words):
        raise ValueError('u64 word required')
    return b''.join(word.to_bytes(8, 'little') for word in words)


def byte_case(function, name, raw, initial=MARKER):
    return {'id': function + ':' + name, 'function': function,
            'arguments': [{'bytes_hex': raw.hex()}, {'bytes_hex': initial.hex()}]}


def pair_case(function, name, left, right):
    return byte_case(function, name, words_bytes([left, right]))


def edge_words():
    return (0, SIGN, 1, SIGN | 1, MAX_SUBNORMAL, MIN_NORMAL, MIN_NORMAL + 1,
            ONE, NEG_ONE, ONE + 1, HALF, TWO, power_word(-53),
            MAX_FINITE, MAX_FINITE - 1, SIGN | MAX_FINITE)


def scalar_edges(function):
    result = []
    for index, value in enumerate(edge_words()):
        pairs = ((value, 0), (value, SIGN), (value, value ^ SIGN), (value, value))
        for mode, pair in enumerate(pairs):
            result.append(pair_case(function, f'edge:{index}:{mode}', *pair))
    assert len(result) == 64
    return result


def add_rounding_cases():
    function = 'f64_add_rne'
    result = []
    for exponent in (-1021, -1000, -53, -1, 0, 1, 500):
        base, half_ulp = power_word(exponent), power_word(exponent - 53)
        pairs = ((base, half_ulp), (base, half_ulp + 1),
                 (base, half_ulp - 1), (base + 1, half_ulp))
        for index, pair in enumerate(pairs):
            for sign in (0, SIGN):
                result.append(pair_case(function, f'normal_midpoint:{exponent}:{index}:{sign >> 63}',
                                        pair[0] ^ sign, pair[1] ^ sign))
    half = power_word(970)
    pairs = ((MAX_FINITE, half - 1), (MAX_FINITE, half),
             (MAX_FINITE, half + 1), (MAX_FINITE - 1, half))
    for index, pair in enumerate(pairs):
        for sign in (0, SIGN):
            result.append(pair_case(function, f'overflow_midpoint:{index}:{sign >> 63}',
                                    pair[0] ^ sign, pair[1] ^ sign))
    assert len(result) == 64
    return result


def multiply_rounding_cases():
    pairs = (
        (1, HALF), (1, HALF + 1), (1, HALF - 1),
        (3, HALF), (5, HALF), (7, HALF),
        (MIN_NORMAL, HALF), (MIN_NORMAL, ONE - 1),
        (MIN_NORMAL, ONE + 1),
        (MAX_FINITE, ONE), (MAX_FINITE, ONE + 1), (MAX_FINITE, ONE - 1),
        (ONE + 1, ONE - 2), (ONE + 1, ONE + 1),
        (ONE + 1, 0x3ff8000000000000), (ONE + 3, 0x3ff8000000000000),
    )
    result = []
    for index, pair in enumerate(pairs):
        for left_sign in (0, SIGN):
            for right_sign in (0, SIGN):
                result.append(pair_case('f64_mul_rne',
                    f'rounding:{index}:{left_sign >> 63}:{right_sign >> 63}',
                    pair[0] ^ left_sign, pair[1] ^ right_sign))
    assert len(result) == 64
    return result


def next_state(state):
    return (6364136223846793005 * state + 1442695040888963407) & MASK64


def finite_from_state(state):
    return state ^ (1 << 52) if (state >> 52) & 2047 == 2047 else state


def fixed_pairs(function, seed):
    result = []
    state = seed
    for index in range(64):
        state = next_state(state)
        left = finite_from_state(state)
        state = next_state(state)
        right = finite_from_state(state)
        result.append(pair_case(function, f'fixed_lcg:{index}', left, right))
    return result


def extent_cases(function, length):
    result = []
    for actual in (length - 1, length + 1):
        result.append(byte_case(function, f'bad_input_extent:{actual}', bytes(actual)))
    for actual in (7, 9):
        result.append(byte_case(function, f'bad_output_extent:{actual}', bytes(length), b'\xa5' * actual))
    return result


def scalar_nonfinite_cases(function):
    result = []
    for index, word in enumerate(NONFINITE_WORDS):
        partner = 0 if index < 3 else ONE
        pair = (word, partner) if index % 2 == 0 else (partner, word)
        result.append(pair_case(function, f'nonfinite:{index}', *pair))
    return result


def scalar_cases(function):
    if function == 'f64_add_rne':
        result = scalar_edges(function) + add_rounding_cases() + fixed_pairs(function, 0x3b67c274e91c0001)
    elif function == 'f64_mul_rne':
        result = scalar_edges(function) + multiply_rounding_cases() + fixed_pairs(function, 0x3b67c274e91c0002)
    else:
        raise ValueError('unknown scalar export')
    assert len(result) == 192
    result += extent_cases(function, 16) + scalar_nonfinite_cases(function)
    if function == 'f64_add_rne':
        result.append(byte_case(function, 'extent_precedes_nonfinite',
                                words_bytes([NONFINITE_WORDS[0], ONE])[:-1]))
    assert len(result) == (203 if function == 'f64_add_rne' else 202)
    return result


def padded_dot(name, left, right=None):
    if len(left) > 53 or right is not None and len(right) > 53:
        raise ValueError('dot53 fixture overflow')
    if right is None:
        right = [ONE] * len(left)
    if len(left) != len(right):
        raise ValueError('paired fixture length differs')
    left, right = list(left) + [0] * (53 - len(left)), list(right) + [0] * (53 - len(right))
    return byte_case('f64_dot53_rne', name, words_bytes(left + right))


def directed_dot_cases():
    result = [
        padded_dot('all_positive_zero', [0] * 53, [0] * 53),
        padded_dot('negative_zero_products_positive_zero_accumulator', [SIGN] * 53, [ONE] * 53),
        padded_dot('subnormal_half_products_not_fma', [1] * 53, [HALF] * 53),
        padded_dot('order_one_half_ulp_minus_one', [ONE, power_word(-53), NEG_ONE]),
        padded_dot('order_one_minus_one_half_ulp', [ONE, NEG_ONE, power_word(-53)]),
        padded_dot('sum_overflow_at_midpoint', [MAX_FINITE, power_word(970)]),
        padded_dot('finite_maximum_cancellation', [MAX_FINITE, SIGN | MAX_FINITE, 1]),
        padded_dot('normal_half_subnormal_products', [MIN_NORMAL] * 53, [HALF] * 53),
        padded_dot('fiftythree_minimum_subnormals', [1] * 53),
        padded_dot('negative_half_minimum_products', [SIGN | 1] * 53, [HALF] * 53),
        padded_dot('product_overflow_before_cancellation', [MAX_FINITE, SIGN | MAX_FINITE], [TWO, TWO]),
        padded_dot('separate_product_rounding_not_fma', [ONE + 1, NEG_ONE], [ONE - 2, ONE]),
        padded_dot('subnormal_normal_boundary', [MAX_SUBNORMAL, 1]),
        padded_dot('normal_minus_maximum_subnormal', [MIN_NORMAL, SIGN | MAX_SUBNORMAL]),
        padded_dot('alternating_minimum_subnormal', [1, SIGN | 1] * 26 + [1]),
        padded_dot('one_then_fiftytwo_half_ulp_terms', [ONE] + [power_word(-53)] * 52),
    ]
    assert len(result) == 16
    return result


def structured_dot_cases():
    result = []
    state = 0x3b67c274e91c0053
    for case_index in range(32):
        vectors = [[], []]
        for vector in vectors:
            for _ in range(53):
                state = next_state(state)
                exponent = 1003 + ((state >> 48) % 41)
                vector.append((state & SIGN) | (exponent << 52) | (state & ((1 << 52) - 1)))
        result.append(padded_dot(f'dense_moderate:{case_index}', *vectors))
    for case_index in range(8):
        left, right = [], []
        for _ in range(53):
            state = next_state(state)
            left.append((state & SIGN) | (state & ((1 << 52) - 1)))
            state = next_state(state)
            right.append((state & SIGN) | (HALF + ((state % 3) - 1)))
        result.append(padded_dot(f'dense_underflow:{case_index}', left, right))
    for case_index in range(8):
        left, right = [1 if case_index % 2 == 0 else SIGN | 1], [ONE]
        for pair_index in range(26):
            state = next_state(state)
            exponent = -1000 + (state % 1901)
            magnitude = power_word(exponent)
            left.extend([magnitude, magnitude ^ SIGN])
            right.extend([ONE, ONE])
        result.append(padded_dot(f'wide_exact_product_pairs:{case_index}', left, right))
    assert len(result) == 48
    return result


def dot_cases():
    result = directed_dot_cases() + structured_dot_cases()
    assert len(result) == 64
    result += extent_cases('f64_dot53_rne', 848)
    for index, word in enumerate(NONFINITE_WORDS):
        result.append(padded_dot(f'nonfinite_last_term:{index}', [0] * 52 + [word], [ONE] * 53))
    result.append(padded_dot('first_overflow_precedes_later_nonfinite',
                  [MAX_FINITE] + [0] * 51 + [NONFINITE_WORDS[0]],
                  [TWO] + [ONE] * 52))
    assert len(result) == 75
    return result


def grouped_cases():
    groups = {'add': scalar_cases('f64_add_rne'),
              'multiply': scalar_cases('f64_mul_rne'),
              'dot53': dot_cases()}
    assert {name: len(rows) for name, rows in groups.items()} == {'add': 203, 'multiply': 202, 'dot53': 75}
    assert len({case['id'] for rows in groups.values() for case in rows}) == 480
    return groups
