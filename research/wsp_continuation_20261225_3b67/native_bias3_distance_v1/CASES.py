"""Thirty-two predeclared mathematical packets; nothing is constructed at import."""
FUNCTION = "exact_bias3_distance_ball"
SIGN = 1 << 63
ONE = 0x3ff0000000000000
HALF = 0x3fe0000000000000
QUARTER = 0x3fd0000000000000
MAXIMUM = 0x7fefffffffffffff
FRACTION = (1 << 52) - 1
MARKER = bytes.fromhex("a55ac33c969669a5")
TOTAL_CASES = 32
VALID_CASES = 22
WITHIN_CASES = 16
OUTSIDE_CASES = 6
REFUSAL_CASES = 10


def pack(words):
    return b"".join(word.to_bytes(8, "little") for word in words)


def case(name, pairs, radius, status, within=None, mutation=None):
    if len(pairs) != 3 or any(len(pair) != 2 for pair in pairs):
        raise ValueError("three old/new pairs")
    raw = pack([word for pair in pairs for word in pair] + [radius])
    workspace = bytes([0xa5]) * 3168
    output = MARKER
    if mutation == "input_short":
        raw = raw[:-1]
    elif mutation == "input_long":
        raw += b"\x00"
    elif mutation == "workspace_short":
        workspace = workspace[:-1]
    elif mutation == "output_short":
        output = output[:-1]
    elif mutation is not None:
        raise ValueError("unknown frozen extent mutation")
    return {"id": FUNCTION + ":" + name, "function": FUNCTION,
            "arguments": [{"bytes_hex": blob.hex()} for blob in (raw, workspace, output)],
            "contract_expected_status": status, "contract_expected_within": within,
            "scope": "fixed artificial byte packet; not a real model bias or budget"}


def grouped_cases():
    zero = ((0, 0), (0, 0), (0, 0))
    rows = [
        case("zero_budget_same_zero", zero, 0, 0, 1),
        case("old_new_signed_zero_values_equal", ((SIGN, 0), (0, SIGN), (SIGN, SIGN)), 0, 0, 1),
        case("zero_budget_same_nonzero", ((ONE, ONE), (SIGN | HALF, SIGN | HALF), (1, 1)), 0, 0, 1),
        case("zero_budget_different_min_subnormal", ((0, 1), (0, 0), (0, 0)), 0, 0, 0),
        case("min_subnormal_difference_equal", ((0, 1), (0, 0), (0, 0)), 1, 0, 1),
        case("opposite_subnormal_difference_equal", ((1, SIGN | 1), (0, 0), (0, 0)), 2, 0, 1),
        case("two_min_subnormal_axes_outside", ((0, 1), (0, SIGN | 1), (0, 0)), 1, 0, 0),
        case("normal_subnormal_adjacent_difference", ((FRACTION, 1 << 52), (0, 0), (0, 0)), 1, 0, 1),
        case("adjacent_one_exact_radius", ((ONE, ONE + 1), (0, 0), (0, 0)), 971 << 52, 0, 1),
        case("adjacent_one_radius_previous_word", ((ONE, ONE + 1), (0, 0), (0, 0)), (971 << 52) - 1, 0, 0),
        case("large_same_sign_cancellation", ((0x4340000000000000, 0x4340000000000001), (0, 0), (0, 0)), 0x4000000000000000, 0, 1),
        case("rounded_difference_would_hide_excess", ((ONE, SIGN | 1), (0, 0), (0, 0)), ONE, 0, 0),
        case("three_equal_maximum_cancellation", ((MAXIMUM, MAXIMUM), (SIGN | MAXIMUM, SIGN | MAXIMUM), (MAXIMUM, MAXIMUM)), 0, 0, 1),
        case("finite_operands_difference_overflows_f64", ((MAXIMUM, SIGN | MAXIMUM), (0, 0), (0, 0)), MAXIMUM, 0, 0),
        case("maximum_adjacent_difference_equal", ((MAXIMUM - 1, MAXIMUM), (0, 0), (0, 0)), 1994 << 52, 0, 1),
        case("negative_maximum_adjacent_difference", ((SIGN | MAXIMUM, SIGN | (MAXIMUM - 1)), (0, 0), (0, 0)), 1994 << 52, 0, 1),
        case("nonzero_parent_pythagorean_boundary", ((ONE, 0x3ff6000000000000), (SIGN | ONE, SIGN | HALF), (QUARTER, QUARTER)), 0x3fe4000000000000, 0, 1),
        case("third_coordinate_source_order", ((ONE, ONE), (SIGN | ONE, SIGN | ONE), (0, ONE)), ONE, 0, 1),
        case("cross_term_odd_shift31", (((15 << 52) | FRACTION, (17 << 52) | FRACTION), (0, 0), (0, 0)), 18 << 52, 0, 1),
        case("long_borrow_chain", ((ONE, 23 << 52), (0, 0), (0, 0)), ONE, 0, 1),
        case("wide_exponent_exact_difference", ((MAXIMUM, 1), (0, 0), (0, 0)), MAXIMUM, 0, 1),
        case("three_opposite_maximum_capacity", ((MAXIMUM, SIGN | MAXIMUM),) * 3, MAXIMUM, 0, 0),
        case("input_short_precedes_nonfinite", ((0x7ff8000000000001, 0), (0, 0), (0, 0)), ONE, 3, mutation="input_short"),
        case("input_long", zero, ONE, 3, mutation="input_long"),
        case("workspace_short", zero, ONE, 3, mutation="workspace_short"),
        case("output_short_precedes_bad_radius", zero, SIGN | ONE, 3, mutation="output_short"),
        case("nan_last_old_word", ((0, 0), (0, 0), (0x7ff8000000000001, 0)), ONE, 1),
        case("infinite_new_precedes_negative_radius", ((0, 0), (0, 0), (0, 0xfff0000000000000)), SIGN | ONE, 1),
        case("nan_radius", zero, 0x7ff8000000000001, 1),
        case("infinite_radius", zero, 0x7ff0000000000000, 1),
        case("negative_zero_radius", zero, SIGN, 4),
        case("negative_finite_radius", zero, SIGN | ONE, 4),
    ]
    if len(rows) != TOTAL_CASES or len({row["id"] for row in rows}) != TOTAL_CASES:
        raise ValueError("fixed menu identity")
    return {"bias3_distance": rows}
