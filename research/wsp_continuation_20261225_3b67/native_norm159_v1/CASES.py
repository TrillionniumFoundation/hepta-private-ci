"""Twenty-six predeclared mathematical byte packets; not constructed at import."""
FUNCTION = "exact_norm159_ball"
SIGN = 1 << 63
ONE = 0x3ff0000000000000
FRACTION = (1 << 52) - 1
MAXIMUM = 0x7fefffffffffffff
R_WORD = (1022 << 52) | ((708199901541993 << 3) - (1 << 52))
MARKER = bytes.fromhex("a55ac33c969669a5")
TOTAL_CASES = 26
VALID_CASES = 16
REFUSAL_CASES = 10


def pack(words):
    return b"".join(word.to_bytes(8, "little") for word in words)


def case(name, nonzero, radius, status, within=None, mutation=None, signed_zeros=False):
    words = [SIGN if signed_zeros and i % 2 else 0 for i in range(159)]
    for index, word in nonzero.items():
        words[index] = word
    raw = pack(words + [radius])
    work = bytes([0xa5]) * 2112
    output = MARKER
    if mutation == "input_short":
        raw = raw[:-1]
    elif mutation == "input_long":
        raw += b"\x00"
    elif mutation == "workspace_short":
        work = work[:-1]
    elif mutation == "output_short":
        output = output[:-1]
    elif mutation is not None:
        raise ValueError("unknown fixed extent mutation")
    return {"id": FUNCTION + ":" + name, "function": FUNCTION,
            "arguments": [{"bytes_hex": blob.hex()} for blob in (raw, work, output)],
            "contract_expected_status": status, "contract_expected_within": within,
            "scope": "fixed mathematical fixture; no checkpoint or model"}


def grouped_cases():
    rows = [
        case("positive_zero", {}, ONE, 0, 1),
        case("signed_zero_min_radius", {}, 1, 0, 1, signed_zeros=True),
        case("min_subnormal_equal", {0: 1}, 1, 0, 1),
        case("two_min_subnormals_outside", {0: 1, 158: SIGN | 1}, 1, 0, 0),
        case("max_subnormal_inside_min_normal", {0: FRACTION}, 1 << 52, 0, 1),
        case("min_normal_equal", {158: 1 << 52}, 1 << 52, 0, 1),
        case("min_normal_next_outside", {0: (1 << 52) + 1}, 1 << 52, 0, 0),
        case("source_radius_equal", {0: R_WORD}, R_WORD, 0, 1),
        case("source_radius_previous_inside", {0: R_WORD - 1}, R_WORD, 0, 1),
        case("source_radius_next_outside", {0: R_WORD + 1}, R_WORD, 0, 0),
        case("pythagorean_boundary", {0: 0x3fd8000000000000, 158: 0x3fe0000000000000},
             0x3fe4000000000000, 0, 1),
        case("maximum_finite_equal", {0: MAXIMUM}, MAXIMUM, 0, 1),
        case("two_maximum_finite_outside", {0: MAXIMUM, 158: SIGN | MAXIMUM}, MAXIMUM, 0, 0),
        case("dense_subnormal_carry", {i: FRACTION for i in range(159)}, 1 << 52, 0, 0),
        case("shift30_inside", {0: (16 << 52) | FRACTION}, 17 << 52, 0, 1),
        case("wide_exponent_support", {0: SIGN | 1, 1: 1 << 52,
             2: (16 << 52) | FRACTION, 3: (17 << 52) | FRACTION,
             4: (512 << 52) | FRACTION, 5: (1023 << 52) | FRACTION,
             158: (2045 << 52) | FRACTION}, MAXIMUM, 0, 1),
        case("input_short_precedes_nan", {0: 0x7ff8000000000001}, ONE, 3,
             mutation="input_short"),
        case("input_long", {}, ONE, 3, mutation="input_long"),
        case("workspace_short", {}, ONE, 3, mutation="workspace_short"),
        case("output_short_precedes_bad_source", {0: 0x7ff8000000000001}, SIGN | ONE, 3,
             mutation="output_short"),
        case("nan_last_delta", {158: 0x7ff8000000000001}, ONE, 1),
        case("infinite_radius", {}, 0x7ff0000000000000, 1),
        case("nonfinite_precedes_negative_radius", {0: 0xfff0000000000000}, SIGN | ONE, 1),
        case("positive_zero_radius", {}, 0, 4),
        case("negative_zero_radius", {}, SIGN, 4, signed_zeros=True),
        case("negative_finite_radius", {}, SIGN | ONE, 4),
    ]
    if len(rows) != TOTAL_CASES or len({row["id"] for row in rows}) != TOTAL_CASES:
        raise ValueError("fixed menu identity")
    return {"norm159": rows}
