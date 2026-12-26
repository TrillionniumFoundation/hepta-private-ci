"""Fixed 224-case division menu. No oracle import or generation at import time."""
SIGN = 1 << 63
MASK64 = (1 << 64) - 1
MAGNITUDE = SIGN - 1
ONE = 0x3ff0000000000000
NEG_ONE = SIGN | ONE
HALF = 0x3fe0000000000000
TWO = 0x4000000000000000
THREE = 0x4008000000000000
MIN_NORMAL = 0x0010000000000000
MAX_SUBNORMAL = MIN_NORMAL - 1
MAX_FINITE = 0x7fefffffffffffff
MARKER = bytes.fromhex("a55ac33c969669a5")
NONFINITE_WORDS = (
    0x7ff0000000000000, 0xfff0000000000000,
    0x7ff8000000000001, 0x7ff8000000000002,
    0x7ff8000000000004, 0x7ff0000000000001,
)


def pack_words(left, right):
    if any(type(word) is not int or not 0 <= word < 1 << 64 for word in (left, right)):
        raise ValueError("two exact u64 words required")
    return left.to_bytes(8, "little") + right.to_bytes(8, "little")


def byte_case(name, raw, section, initial=MARKER, guard_status=None):
    case = {"id": "f64_div_rne:" + name, "function": "f64_div_rne",
            "section": section,
            "arguments": [{"bytes_hex": raw.hex()}, {"bytes_hex": initial.hex()}]}
    if guard_status is not None:
        case["contract_expected_status"] = guard_status
    return case


def body_case(name, numerator, denominator, section):
    if ((numerator >> 52) & 2047) == 2047 or ((denominator >> 52) & 2047) == 2047 or not denominator & MAGNITUDE:
        raise ValueError("finite body with nonzero denominator required")
    return byte_case(name, pack_words(numerator, denominator), section)


def edge_cases():
    numerators = (
        0, SIGN, 1, SIGN | 1, MAX_SUBNORMAL, MIN_NORMAL, MIN_NORMAL + 1,
        ONE, NEG_ONE, ONE + 1, HALF, TWO, 0x3ca0000000000000,
        MAX_FINITE, MAX_FINITE - 1, SIGN | MAX_FINITE,
    )
    denominators = (ONE, NEG_ONE, MIN_NORMAL, MAX_FINITE)
    cases = [body_case(f"edge:{i}:{j}", x, y, "finite_edge")
             for i, x in enumerate(numerators) for j, y in enumerate(denominators)]
    assert len(cases) == 64
    return cases


def boundary_cases():
    pairs = (
        ("half_min_subnormal_even_zero", 1, TWO),
        ("one_and_half_min_subnormal_even_two", 3, TWO),
        ("two_and_half_min_subnormal_even_two", 5, TWO),
        ("three_and_half_min_subnormal_even_four", 7, TWO),
        ("above_half_by_previous_divisor", 1, TWO - 1),
        ("below_half_by_next_divisor", 1, TWO + 1),
        ("normal_half_is_subnormal_exact", MIN_NORMAL, TWO),
        ("normal_over_next_one", MIN_NORMAL, ONE + 1),
        ("normal_over_previous_one", MIN_NORMAL, ONE - 1),
        ("subnormal_normal_midpoint_even_normal", 0x001fffffffffffff, TWO),
        ("maximum_finite_exact", MAX_FINITE, ONE),
        ("overflow_divisor_previous_one", MAX_FINITE, ONE - 1),
        ("finite_divisor_next_one", MAX_FINITE, ONE + 1),
        ("overflow_scale_by_two", MAX_FINITE, HALF),
        ("near_one_quotient_rounding", ONE, ONE + 1),
        ("recurring_one_third", ONE, THREE),
    )
    cases = []
    for name, x, y in pairs:
        for sx in (0, SIGN):
            for sy in (0, SIGN):
                cases.append(body_case(f"boundary:{name}:{sx >> 63}:{sy >> 63}",
                                       x ^ sx, y ^ sy, "finite_boundary"))
    assert len(cases) == 64
    return cases


def next_state(state):
    return (6364136223846793005 * state + 1442695040888963407) & MASK64


def finite_word(word):
    return word ^ (1 << 52) if ((word >> 52) & 2047) == 2047 else word


def fixed_lcg_cases():
    state = 0x3b67c274e91cd1b0
    cases = []
    for index in range(64):
        state = next_state(state)
        numerator = finite_word(state)
        state = next_state(state)
        denominator = finite_word(state)
        if not denominator & MAGNITUDE:
            denominator |= 1
        cases.append(body_case(f"fixed_lcg:{index}", numerator, denominator, "finite_fixed_lcg"))
    return cases


def guard_cases():
    cases = []
    for sx in (0, SIGN):
        for sy in (0, SIGN):
            cases.append(byte_case(f"zero_over_zero:{sx >> 63}:{sy >> 63}",
                pack_words(sx, sy), "guard_zero_over_zero", guard_status=1))
    for i, numerator in enumerate((ONE, NEG_ONE, MAX_FINITE, SIGN | MAX_FINITE)):
        for sy in (0, SIGN):
            cases.append(byte_case(f"division_by_zero:{i}:{sy >> 63}",
                pack_words(numerator, sy), "guard_division_by_zero", guard_status=4))
    for index, word in enumerate(NONFINITE_WORDS):
        cases.append(byte_case(f"nonfinite_before_zero_denominator:{index}",
            pack_words(word, 0), "guard_nonfinite_priority", guard_status=1))
        cases.append(byte_case(f"nonfinite_before_zero_numerator:{index}",
            pack_words(0, word), "guard_nonfinite_priority", guard_status=1))
    raw = pack_words(ONE, ONE)
    cases.append(byte_case("bad_input_extent:15", raw[:-1], "guard_extent", guard_status=3))
    cases.append(byte_case("bad_input_extent:17", raw + b"\x00", "guard_extent", guard_status=3))
    for length in (7, 9):
        cases.append(byte_case(f"bad_output_extent:{length}", raw, "guard_extent",
                               initial=b"\xa5" * length, guard_status=3))
    cases.append(byte_case("extent_before_nonfinite",
        pack_words(NONFINITE_WORDS[0], 0)[:-1], "guard_extent_priority", guard_status=3))
    cases.append(byte_case("extent_before_zero_over_zero",
        pack_words(0, SIGN), "guard_extent_priority", initial=b"\xa5" * 7, guard_status=3))
    cases.append(byte_case("extent_before_division_by_zero",
        pack_words(ONE, SIGN), "guard_extent_priority", initial=b"\xa5" * 9, guard_status=3))
    cases.append(byte_case("extent_before_overflow",
        pack_words(MAX_FINITE, MIN_NORMAL) + b"\x00", "guard_extent_priority", guard_status=3))
    assert len(cases) == 32
    assert {status: sum(x["contract_expected_status"] == status for x in cases)
            for status in (1, 3, 4)} == {1: 16, 3: 8, 4: 8}
    return cases


def grouped_cases():
    cases = edge_cases() + boundary_cases() + fixed_lcg_cases() + guard_cases()
    assert len(cases) == 224 and len({case["id"] for case in cases}) == 224
    return {"divide": cases}
