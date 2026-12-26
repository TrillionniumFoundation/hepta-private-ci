"""Forty frozen hand thresholds and twenty contract refusals; no work on import."""
FUNCTION = "first_stopping_threshold_rn64"
S = 1 << 63
ONE = 0x3FF0000000000000
HALF = 0x3FE0000000000000
TWO = 0x4000000000000000
P52, P53, P54, P55 = (971 << 52, 970 << 52, 969 << 52, 968 << 52)
BIG = (1020 + 1023) << 52
MARKER = bytes.fromhex("a55ac33c969669a55aa53cc36969965a")
TOTAL_CASES = 60
VALID_CASES = 40
REFUSAL_CASES = 20

# This exact literal AST is retained from the previously qualified inverse menu.
# id, u, b, T, scale exponent, weak first word, strict first word.
PAIRS = (
    ("unit_bias", 0, ONE, 0, 0, ONE, ONE + 1),
    ("unit_u", ONE, 0, 0, 0, ONE, ONE + 1),
    ("negative_u", S | ONE, 0, 0, 0, 0, 0),
    ("minsub_bias", 0, 1, 0, 0, 1, 2),
    ("minsub_u", 1, 0, 0, 0, 1, 2),
    ("positive_zeros", 0, 0, 0, 0, 0, 1),
    ("negative_zeros", S, S, S, 0, 0, 1),
    ("mixed_zeros", S, 0, 0, 0, 0, 1),
    ("unit_to_half_tie", 0, ONE, HALF, 0, HALF - 1, HALF + 1),
    ("two_adds_to_half_tie", HALF, HALF, HALF, 0, HALF - 1, HALF + 1),
    ("positive_bias_plateau", S | HALF, HALF, 0, 0, 0, P55 + 1),
    ("negative_bias_plateau", HALF, S | HALF, 0, 0, 0, P54 + 1),
    ("two_to_one_tie", 0, TWO, ONE, 1, ONE - 1, ONE + 1),
    ("rounding_counterexample_q2", ONE + 1, S | ONE, 0, 1,
     P53 + 1, P52 | (1 << 51)),
    ("rounding_counterexample_q1", 0, P52, 0, 0, P52, P52 + 1),
    ("maximum_scale_cancellation", BIG, BIG, 0, 1020,
     BIG + (1 << 52), BIG + (1 << 52) + 1),
    ("subnormal_terminal", 0, 1, 1, 0, 0, 1),
    ("even_subnormal_terminal", 0, 3, 2, 0, 1, 2),
    ("maximum_scale_small_terminal", 0, BIG, ONE, 1020, BIG, BIG),
    ("already_strict_at_origin", 0, 0, ONE, 0, 0, 0),
)


def case(name, words, status, hand=None, mutation=None):
    if len(words) != 5 or any(type(word) is not int or not 0 <= word < (1 << 64) for word in words):
        raise ValueError("five exact u64 wire words")
    raw = b"".join(word.to_bytes(8, "little") for word in words)
    output = MARKER
    if mutation == "input_short":
        raw = raw[:-1]
    elif mutation == "input_long":
        raw += b"\x00"
    elif mutation == "output_short":
        output = output[:-1]
    elif mutation == "output_long":
        output += b"\x00"
    elif mutation is not None:
        raise ValueError("unregistered extent mutation")
    return {"id": FUNCTION + ":" + name, "function": FUNCTION,
            "arguments": [{"bytes_hex": blob.hex()} for blob in (raw, output)],
            "contract_expected_status": status, "hand_threshold_word": hand,
            "scope": "fixed artificial words; no real model, threshold scan, or policy"}


def grouped_cases():
    rows = []
    for name, u, bias, terminal, exponent, weak, strict in PAIRS:
        rows.append(case(name + ":weak", (u, bias, terminal, 0, exponent), 0, weak))
        rows.append(case(name + ":strict", (u, bias, terminal, 1, exponent), 0, strict))
    rows.extend([
        case("input_short_precedes_nan", (0x7ff8000000000001, 0, 0, 0, 0), 3,
             mutation="input_short"),
        case("input_long", (0, 0, 0, 0, 0), 3, mutation="input_long"),
        case("output_short_precedes_domain", (0, 0, 0, 2, 1021), 3,
             mutation="output_short"),
        case("output_long", (0, 0, 0, 0, 0), 3, mutation="output_long"),
        case("u_nan_precedes_bad_integers", (0x7ff8000000000001, 0, 0, 2, 1021), 1),
        case("b_positive_infinity", (0, 0x7ff0000000000000, 0, 0, 0), 1),
        case("terminal_nan", (0, 0, 0x7ff8000000000001, 0, 0), 1),
        case("u_negative_infinity", (0xfff0000000000000, 0, 0, 0, 0), 1),
        case("terminal_positive_infinity", (0, 0, 0x7ff0000000000000, 0, 0), 1),
        case("b_negative_infinity_precedes_domain", (0, 0xfff0000000000000, S | 1, 2, 1021), 1),
        case("strict_two", (0, 0, 0, 2, 0), 4),
        case("strict_unsigned_maximum", (0, 0, 0, (1 << 64) - 1, 0), 4),
        case("exponent_1021", (0, 0, 0, 0, 1021), 4),
        case("exponent_unsigned_maximum", (0, 0, 0, 0, (1 << 64) - 1), 4),
        case("u_above_scale", (ONE + 1, 0, 0, 0, 0), 4),
        case("u_below_negative_scale", (S | (ONE + 1), 0, 0, 0, 0), 4),
        case("b_above_scale", (0, ONE + 1, 0, 0, 0), 4),
        case("b_below_negative_scale", (0, S | (ONE + 1), 0, 0, 0), 4),
        case("negative_nonzero_terminal", (0, 0, S | 1, 0, 0), 4),
        case("terminal_above_one", (0, 0, ONE + 1, 0, 0), 4),
    ])
    if len(rows) != TOTAL_CASES or len({row["id"] for row in rows}) != TOTAL_CASES:
        raise ValueError("fixed menu identity")
    return {"stopping_threshold": rows}
