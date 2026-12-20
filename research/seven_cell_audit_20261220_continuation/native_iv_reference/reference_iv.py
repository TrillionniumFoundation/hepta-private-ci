"""Exact integer specification for separate-instrument 26-byte IV frames.

Unbounded host integers are not native qualification or exogeneity evidence.
"""

import struct

ROW_FORMAT = "<iiiiHhhhh"
ROW_BYTES = 26
OUTPUT_BYTES = 240
MAX_STATE = 1 << 27
REJECT = 0xFFFFFFFF


def bump(cost, key, amount=1):
    if cost is not None:
        cost[key] = cost.get(key, 0) + amount


def rounded_box(numerator, denominator, lower, upper, cost=None):
    """Integer threshold search, independently checked by Fraction floor."""
    if denominator <= 0:
        raise ValueError("positive denominator required")
    answer, left, right = lower, lower, upper
    while left <= right:
        midpoint = (left + right) // 2
        bump(cost, "integer_threshold_comparisons")
        if 2 * numerator >= (2 * midpoint - 1) * denominator:
            answer, left = midpoint, midpoint + 1
        else:
            right = midpoint - 1
    return answer


def statistics(rows, cost=None):
    a = b = c = e = energy = 0
    for hx, hy, zx, zy, ticks, ux, uy, wx, wy in rows:
        rx, ry = zx - hx - 16 * ticks * ux, zy - hy - 16 * ticks * uy
        a += ticks * ticks * (wx * zx + wy * zy)
        b += ticks * ticks * (-wy * zx + wx * zy)
        c -= 65536 * ticks * (wx * rx + wy * ry)
        e += 65536 * ticks * (-wy * rx + wx * ry)
        energy += ticks * ticks * (wx * wx + wy * wy)
        bump(cost, "integer_moment_rows")
    return {
        "A": a,
        "B": b,
        "C": c,
        "E": e,
        "Q": energy,
        "D": a * a + b * b,
        "N_lambda": a * c - b * e,
        "N_omega": b * c + a * e,
    }


def signed192(value):
    if abs(value).bit_length() > 192:
        raise ArithmeticError("ABI magnitude exceeded")
    return struct.pack("<q", (value > 0) - (value < 0)) + abs(value).to_bytes(
        24, "little"
    )


def encode_candidate(rows, values, cost=None):
    denominator = values["D"]
    if denominator <= 0:
        raise ValueError("HOLD has no candidate output")
    coefficients = [
        rounded_box(values["N_lambda"], denominator, 64, 512, cost),
        rounded_box(values["N_omega"], denominator, -768, 768, cost),
    ]
    raw = struct.pack("<IIHhI", 1, 1, *coefficients, len(rows))
    raw += b"".join(signed192(values[key]) for key in ("A", "B", "C", "E"))
    raw += struct.pack("<Q", values["Q"]) + denominator.to_bytes(24, "little")
    raw += signed192(values["N_lambda"]) + signed192(values["N_omega"])
    if len(raw) != OUTPUT_BYTES:
        raise ArithmeticError("candidate layout differs from ABI")
    return raw


def apply_abi(source, output, workspace, cost=None):
    """Only a completely valid informative frame mutates output."""
    bump(cost, "reference_abi_calls")
    if len(workspace) != 16 or len(output) != OUTPUT_BYTES:
        return REJECT
    count, prior_lam, prior_omega, version = struct.unpack("<QHhI", workspace)
    if (
        version != 1
        or count > 512
        or len(source) != ROW_BYTES * count
        or not 64 <= prior_lam <= 512
        or not -768 <= prior_omega <= 768
    ):
        return REJECT
    rows = []
    for index in range(count):
        row = struct.unpack_from(ROW_FORMAT, source, index * ROW_BYTES)
        hx, hy, zx, zy, ticks, ux, uy, wx, wy = row
        bump(cost, "reference_validation_row_visits")
        if (
            any(abs(x) > MAX_STATE for x in (hx, hy, zx, zy))
            or hx * hx + hy * hy > MAX_STATE * MAX_STATE
            or zx * zx + zy * zy > MAX_STATE * MAX_STATE
            or ticks > 512
            or any(abs(x) > 4096 for x in (ux, uy, wx, wy))
        ):
            return REJECT
        rows.append(row)
    values = statistics(rows, cost)
    if values["D"] == 0:
        bump(cost, "reference_HOLD")
        return 0
    output[:] = encode_candidate(rows, values, cost)
    bump(cost, "reference_candidates")
    return OUTPUT_BYTES
