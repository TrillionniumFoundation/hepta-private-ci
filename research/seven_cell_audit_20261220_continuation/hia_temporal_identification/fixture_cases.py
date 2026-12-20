"""Fixed algebraic boundary fixtures; no RNG, teacher rollout or task labels."""

import struct


def valid_cases():
    s = 1 << 24
    mixed = [
        (3 * s, 4 * s, 4 * s, 3 * s, 17, 4096, -4096),
        (-6 * s, 2 * s, s, -5 * s, 1, -4096, 1024),
        (0, 0, 0, 0, 512, 0, 0),
        (s, -s, -s, s, 0, 4096, 4096),
        (2 * s, -3 * s, -4 * s, -2 * s, 257, -2048, 4096),
    ]
    cancel = [
        (6 * s, 2 * s, 4 * s, 0, 512, 0, 0),
        (2 * s, -2 * s, 4 * s, 0, 512, 0, 0),
    ] * 256
    return [
        ("empty_hold", [], (512, -768)),
        (
            "zero_time_hold",
            [(s, 0, -s, 0, 0, 4096, -4096), (0, s, 0, 0, 0, -4096, 4096)],
            (64, 768),
        ),
        (
            "zero_next_hold",
            [(s, 0, 0, 0, 512, 4096, -4096), (0, -s, 0, 0, 1, 0, 4096)],
            (192, -64),
        ),
        ("known_min_lambda", [(6 * s, 0, 4 * s, 0, 512, 0, 0)], (192, -64)),
        ("max_D_512", [(-8 * s, 0, 8 * s, 0, 512, -4096, -4096)] * 512, (192, -64)),
        ("positive_clamp", [(8 * s, 0, 1, 0, 1, 0, 0)], (192, -64)),
        ("negative_clamp", [(-8 * s, 0, 1, 0, 1, 0, 0)], (192, -64)),
        ("positive_negative_half", [(713, 5, 512, 0, 256, 0, 0)], (192, -64)),
        ("positive_positive_half", [(713, -5, 512, 0, 256, 0, 0)], (192, -64)),
        ("lower_boundary_half", [(639, 1537, 512, 0, 256, 0, 0)], (192, -64)),
        ("upper_boundary_half", [(1535, -1535, 512, 0, 256, 0, 0)], (192, -64)),
        ("upper_outside_half", [(1537, -1537, 512, 0, 256, 0, 0)], (192, -64)),
        ("mixed", mixed, (192, -64)),
        ("mixed_reversed", list(reversed(mixed)), (192, -64)),
        ("signed_cancellation_512", cancel, (192, -64)),
    ]


def ratio_cases():
    d = 1 << 81
    return [
        ("positive_half", 1, 2),
        ("negative_half", -1, 2),
        ("negative_three_halves", -3, 2),
        ("positive_three_halves", 3, 2),
        ("positive_third", 1, 3),
        ("negative_two_thirds", -2, 3),
        ("lambda_lower_half", 127, 2),
        ("lambda_above_lower_half", 129, 2),
        ("lambda_upper_half", 1023, 2),
        ("lambda_above_upper_half", 1025, 2),
        ("omega_inside_lower_half", -1535, 2),
        ("omega_outside_lower_half", -1537, 2),
        ("omega_inside_upper_half", 1535, 2),
        ("omega_outside_upper_half", 1537, 2),
        ("wide_below_positive_half", 64 * d + d // 2 - 1, d),
        ("wide_exact_positive_half", 64 * d + d // 2, d),
        ("wide_above_positive_half", 64 * d + d // 2 + 1, d),
        ("wide_below_negative_half", -2 * d - d // 2 - 1, d),
        ("wide_exact_negative_half", -2 * d - d // 2, d),
        ("wide_above_negative_half", -2 * d - d // 2 + 1, d),
        ("largest_proved_positive", 18 << 86, d),
        ("largest_proved_negative", -(18 << 86), d),
    ]


def rejection_cases():
    s = 1 << 27
    valid = (0, 0, 1, 0, 256, 0, 0)
    source = struct.pack("<iiiiHhh", *valid)
    header = struct.pack("<QHhI", 1, 192, -64, 1)
    cases = [
        ("short_workspace", source, header[:-1], 80),
        ("long_workspace", source, header + b"\x00", 80),
        ("count_513", source, struct.pack("<QHhI", 513, 192, -64, 1), 80),
        ("count_u64_max", source, struct.pack("<QHhI", (1 << 64) - 1, 192, -64, 1), 80),
        ("wrong_version", source, struct.pack("<QHhI", 1, 192, -64, 2), 80),
        ("short_source", source[:-1], header, 80),
        ("long_source", source + b"\x00", header, 80),
        ("short_output", source, header, 79),
        ("long_output", source, header, 81),
        ("lambda_below", source, struct.pack("<QHhI", 1, 63, -64, 1), 80),
        ("lambda_above", source, struct.pack("<QHhI", 1, 513, -64, 1), 80),
        ("omega_below", source, struct.pack("<QHhI", 1, 192, -769, 1), 80),
        ("omega_above", source, struct.pack("<QHhI", 1, 192, 769, 1), 80),
    ]
    invalid_rows = [
        ("h_component", (s + 1, 0, 1, 0, 256, 0, 0)),
        ("h_norm", (s, 1, 1, 0, 256, 0, 0)),
        ("z_component", (0, 0, s + 1, 0, 256, 0, 0)),
        ("z_norm", (0, 0, s, 1, 256, 0, 0)),
        ("time_above", (0, 0, 1, 0, 513, 0, 0)),
        ("drive_x_above", (0, 0, 1, 0, 256, 4097, 0)),
        ("drive_y_below", (0, 0, 1, 0, 256, 0, -4097)),
        ("h_signed32_min", (-(1 << 31), 0, 1, 0, 256, 0, 0)),
        ("z_negative_component", (0, 0, -s - 1, 0, 256, 0, 0)),
    ]
    for name, row in invalid_rows:
        cases.append((name, struct.pack("<iiiiHhh", *row), header, 80))
    late = source + struct.pack("<iiiiHhh", 0, 0, s, 1, 256, 0, 0)
    cases.append(("late_invalid_row", late, struct.pack("<QHhI", 2, 192, -64, 1), 80))
    return cases
