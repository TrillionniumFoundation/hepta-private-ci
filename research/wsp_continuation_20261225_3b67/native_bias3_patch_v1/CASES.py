"""Thirty fixed synthetic patch packets, including three explicit inverses."""
FUNCTION = "apply_bias3_with_exact_radius"
SIGN = 1 << 63
ONE = 0x3ff0000000000000
HALF = 0x3fe0000000000000
QUARTER = 0x3fd0000000000000
MAXIMUM = 0x7fefffffffffffff
QNAN = 0x7ff8000000000001
INFINITY = 0x7ff0000000000000
MARKER = bytes.fromhex("a55ac33c969669a5")
TOTAL_CASES = 30
STATUS_COUNTS = {0: 11, 1: 4, 3: 6, 4: 2, 5: 4, 6: 3}
DISTANCE_ORACLE_CALLS = 18


def packed(words):
    return b"".join(w.to_bytes(8, "little") for w in words)


def packet(name, old, new, radius, status, *, belief=HALF, mutation=None, inverse_of=None):
    if len(old) != 3 or len(new) != 3:
        raise ValueError("three source and target words")
    raw = packed([w for pair in zip(old, new) for w in pair] + [radius])
    parent = packed([*old, belief])
    model, work, output = parent, bytes([0xa5]) * 3168, MARKER
    if mutation == "input_short": raw = raw[:-1]
    elif mutation == "input_long": raw += b"\0"
    elif mutation == "parent_short": parent = parent[:-1]
    elif mutation == "model_short": model = model[:-1]
    elif mutation == "work_short": work = work[:-1]
    elif mutation == "output_short": output = output[:-1]
    elif mutation == "model_first_stale": model = (model[0] ^ 1).to_bytes(1, "little") + model[1:]
    elif mutation == "model_belief_stale": model = model[:24] + (model[24] ^ 1).to_bytes(1, "little") + model[25:]
    elif mutation == "packet_parent_stale": raw = (raw[0] ^ 1).to_bytes(1, "little") + raw[1:]
    elif mutation is not None: raise ValueError("unknown fixed mutation")
    return {"id": FUNCTION + ":" + name, "function": FUNCTION,
            "arguments": [{"bytes_hex": b.hex()} for b in (raw, parent, model, work, output)],
            "contract_expected_status": status,
            "expected_new_model_hex": (packed([*new, belief]) if status == 0 else model).hex(),
            "inverse_of": inverse_of,
            "scope": "fixed artificial private buffer; no real checkpoint or live model"}


def grouped_cases():
    zero = (0, 0, 0)
    signed_before, signed_after = (SIGN, 0, SIGN), (0, SIGN, SIGN)
    parent, child = (ONE, SIGN | ONE, QUARTER), (0x3ff6000000000000, SIGN | HALF, QUARTER)
    radius = 0x3fe4000000000000
    rows = [
        packet("zero_identity", zero, zero, 0, 0),
        packet("signed_zero_forward", signed_before, signed_after, 0, 0, belief=SIGN),
        packet("minsub_forward", zero, (1, 0, 0), 1, 0),
        packet("normal_adjacent", (ONE, 0, 0), (ONE + 1, 0, 0), 971 << 52, 0),
        packet("nonzero_boundary_forward", parent, child, radius, 0),
        packet("third_coordinate", (ONE, SIGN | ONE, 0), (ONE, SIGN | ONE, ONE), ONE, 0),
        packet("huge_identity", (MAXIMUM, SIGN | MAXIMUM, MAXIMUM), (MAXIMUM, SIGN | MAXIMUM, MAXIMUM), 0, 0),
        packet("exact_difference_exceeds_rounded", (ONE, 0, 0), (SIGN | 1, 0, 0), ONE, 6),
        packet("two_minsub_axes", zero, (1, SIGN | 1, 0), 1, 6),
        packet("opposite_maximum", (MAXIMUM, 0, 0), (SIGN | MAXIMUM, 0, 0), MAXIMUM, 6),
        packet("signed_zero_inverse", signed_after, signed_before, 0, 0, belief=SIGN, inverse_of="signed_zero_forward"),
        packet("minsub_inverse", (1, 0, 0), zero, 1, 0, inverse_of="minsub_forward"),
        packet("nonzero_boundary_inverse", child, parent, radius, 0, inverse_of="nonzero_boundary_forward"),
        packet("short_packet", zero, zero, ONE, 3, mutation="input_short"),
        packet("long_packet", zero, zero, ONE, 3, mutation="input_long"),
        packet("short_parent", zero, zero, ONE, 3, mutation="parent_short"),
        packet("short_model", zero, zero, ONE, 3, mutation="model_short"),
        packet("short_work", zero, zero, ONE, 3, mutation="work_short"),
        packet("short_output", zero, zero, ONE, 3, mutation="output_short"),
        packet("stale_first", zero, zero, ONE, 5, mutation="model_first_stale"),
        packet("stale_protected", zero, zero, ONE, 5, mutation="model_belief_stale"),
        packet("stale_packet_parent", zero, zero, ONE, 5, mutation="packet_parent_stale"),
        packet("stale_first_precedes_later_nan", (0, 0, QNAN), zero, ONE, 5, mutation="model_first_stale"),
        packet("source_first_nan", (QNAN, 0, 0), zero, ONE, 1),
        packet("protected_infinite", zero, zero, ONE, 1, belief=INFINITY),
        packet("new_infinite", zero, (0, INFINITY, 0), ONE, 1),
        packet("radius_nan", zero, zero, QNAN, 1),
        packet("negative_zero_radius", zero, zero, SIGN, 4),
        packet("negative_radius", zero, zero, SIGN | ONE, 4),
        packet("protected_negative_zero_identity", zero, zero, 0, 0, belief=SIGN),
    ]
    if len(rows) != TOTAL_CASES or len({r["id"] for r in rows}) != TOTAL_CASES:
        raise ValueError("fixed patch menu identity")
    return {"bias3_patch": rows}
