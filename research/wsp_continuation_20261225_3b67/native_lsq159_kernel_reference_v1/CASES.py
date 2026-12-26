"""Twelve fixed 53-dimensional LDL packets; definitions only at import time.

No solver, floating arithmetic, RNG, model, oracle or menu call occurs here.
All numeric words are exact dyadic encodings. Invocation of grouped_cases()
is a separately authorized fixture-generation step.
"""
N = 53
BLOCKS = 3
INPUT_BYTES = 68696
WORKSPACE_BYTES = 13144
OUTPUT_BYTES = 1272
G_WORDS = 8427
B_WORDS = 159
FUNCTION = "ldl159_rne"
SIGN = 1 << 63
ONE = 0x3ff0000000000000
MAX_FINITE = 0x7fefffffffffffff
R_NUMERATOR = 708199901541993
R_EXPONENT = -50
OUTPUT_MARKER = bytes.fromhex("a55ac33c969669a5")


def dyadic_word(numerator, exponent=0):
    """Encode an exactly representable normal dyadic; not a rounding oracle."""
    if type(numerator) is not int or type(exponent) is not int:
        raise ValueError("integer dyadic required")
    if numerator == 0:
        return 0
    sign = SIGN if numerator < 0 else 0
    magnitude = abs(numerator)
    while not magnitude & 1:
        magnitude >>= 1
        exponent += 1
    bits = magnitude.bit_length()
    unbiased = bits - 1 + exponent
    if bits > 53 or not -1022 <= unbiased <= 1023:
        raise ValueError("fixture dyadic must be normal and exact")
    significand = magnitude << (53 - bits)
    return sign | ((unbiased + 1023) << 52) | (significand - (1 << 52))


def words_bytes(words):
    if any(type(word) is not int or not 0 <= word < 1 << 64 for word in words):
        raise ValueError("exact unsigned binary64 words required")
    return b"".join(word.to_bytes(8, "little") for word in words)


def matrix_index(block, row, column):
    return block * N * N + row * N + column


def mixed_words(*, zero_rhs=False):
    gram = [0] * G_WORDS
    rhs = [0] * B_WORDS
    for i in range(N):
        diagonal = 1 << (i % 4)
        gram[matrix_index(0, i, i)] = dyadic_word(diagonal)
        rhs[i] = 0 if zero_rhs else dyadic_word(diagonal, -6)
        for j in range(N):
            gram[matrix_index(1, i, j)] = dyadic_word(min(i, j) + 1)
        row_sum = (i + 1) * (i + 2) // 2 + (N - 1 - i) * (i + 1)
        rhs[N + i] = 0 if zero_rhs else dyadic_word(row_sum, -6)
        gram[matrix_index(2, i, i)] = ONE
        rhs[2 * N + i] = 0 if zero_rhs else dyadic_word(1, -6)
    # Numeric symmetry allows these distinct encodings of exact zero.
    gram[matrix_index(0, 0, 1)] = SIGN
    gram[matrix_index(2, 0, 0)] = dyadic_word(2)
    gram[matrix_index(2, 0, 1)] = ONE
    gram[matrix_index(2, 1, 0)] = ONE
    gram[matrix_index(2, 1, 1)] = dyadic_word(5, -1)
    if not zero_rhs:
        rhs[2 * N] = dyadic_word(3, -6)
        rhs[2 * N + 1] = dyadic_word(7, -7)
    return gram + rhs + [0]


def active_words():
    gram = [0] * G_WORDS
    for block, diagonal in enumerate((1, 3, 7)):
        for i in range(N):
            gram[matrix_index(block, i, i)] = dyadic_word(diagonal)
    rhs = [dyadic_word(R_NUMERATOR, R_EXPONENT + 1)] + [0] * (B_WORDS - 1)
    return gram + rhs + [ONE]


def byte_case(name, raw, status, section, workspace=None, output=None):
    if workspace is None:
        workspace = bytes([0xa5]) * WORKSPACE_BYTES
    if output is None:
        output = OUTPUT_MARKER * B_WORDS
    return {
        "id": FUNCTION + ":" + name,
        "function": FUNCTION,
        "section": section,
        "contract_expected_status": status,
        "arguments": [
            {"bytes_hex": raw.hex()},
            {"bytes_hex": workspace.hex()},
            {"bytes_hex": output.hex()},
        ],
    }


def grouped_cases():
    """Construct the predeclared menu only when explicitly invoked by a driver."""
    mixed = mixed_words()
    raw = words_bytes(mixed)
    cases = [
        byte_case("mixed_interior", raw, 0, "symbolic_success"),
        byte_case("active_common_lambda", words_bytes(active_words()), 0, "symbolic_success"),
        byte_case("zero_rhs", words_bytes(mixed_words(zero_rhs=True)), 0, "symbolic_success"),
    ]
    late = mixed.copy()
    for i in range(N):
        for j in range(N):
            late[matrix_index(2, i, j)] = ONE if i == j else 0
        late[G_WORDS + 2 * N + i] = 0
    late[matrix_index(2, 0, 0)] = SIGN
    cases.append(byte_case("late_pivot_refusal", words_bytes(late), 7, "late_refusal"))
    cases.extend((
        byte_case("input_short", raw[:-1], 3, "extent_refusal"),
        byte_case("workspace_short", raw, 3, "extent_refusal",
                  workspace=bytes([0xa5]) * (WORKSPACE_BYTES - 1)),
        byte_case("output_short", raw, 3, "extent_refusal",
                  output=(OUTPUT_MARKER * B_WORDS)[:-1]),
    ))
    malformed = mixed.copy()
    malformed[G_WORDS + B_WORDS - 1] = 0x7ff8000000000001
    cases.append(byte_case("nonfinite_input", words_bytes(malformed), 1, "early_refusal"))
    malformed = mixed.copy()
    malformed[-1] = SIGN | ONE
    cases.append(byte_case("negative_lambda", words_bytes(malformed), 5, "early_refusal"))
    malformed = mixed.copy()
    malformed[matrix_index(2, 52, 51)] = ONE
    cases.append(byte_case("asymmetric_gram", words_bytes(malformed), 6, "early_refusal"))
    malformed = mixed.copy()
    malformed[0] = 0
    cases.append(byte_case("first_zero_pivot", words_bytes(malformed), 7, "first_pivot_refusal"))
    malformed = mixed.copy()
    malformed[0] = MAX_FINITE
    malformed[-1] = MAX_FINITE
    cases.append(byte_case("first_add_overflow", words_bytes(malformed), 2, "first_pivot_refusal"))
    assert len(cases) == 12
    assert len({case["id"] for case in cases}) == 12
    return {"ldl": cases}
