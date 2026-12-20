"""Fixed algebraic ABI frames; no study seeds, sampled labels or rollouts."""

import struct

ROW_FORMAT = "<iiiiHhhhh"


def algebraic_row(lam, omega, zx, zy, ticks, drive, instrument):
    """Construct an exact discrete equation for numerical qualification only."""
    ux, uy = drive
    wx, wy = instrument
    numerators = (ticks * (-lam * zx - omega * zy), ticks * (-lam * zy + omega * zx))
    if any(value % 65536 for value in numerators):
        raise ArithmeticError("fixed fixture must have integral residual")
    rx, ry = (value // 65536 for value in numerators)
    return (
        zx - 16 * ticks * ux - rx,
        zy - 16 * ticks * uy - ry,
        zx,
        zy,
        ticks,
        ux,
        uy,
        wx,
        wy,
    )


def valid_cases():
    maximum = 1 << 27
    cancellation = [
        (maximum, 0, maximum, 0, 512, 4096, 4096, 4096, 4096),
        (-maximum, 0, -maximum, 0, 512, 4096, 4096, 4096, 4096),
    ]
    mixed = []
    times = [0, 1, 64, 127, 256, 511, 512]
    states = [(65536, 0), (0, 65536), (-65536, 65536), (65536, -65536)]
    drives = [(4096, -4096), (1, 0), (0, 0), (-4096, 4096), (17, -39)]
    for index in range(512):
        zx, zy = states[index % len(states)]
        instrument = (zx // 16, zy // 16) if index % 2 == 0 else (-zy // 16, zx // 16)
        mixed.append(
            algebraic_row(
                192,
                128,
                zx,
                zy,
                times[index % len(times)],
                drives[index % len(drives)],
                instrument,
            )
        )
    exact = algebraic_row(192, 128, 65536, 0, 512, (1, 0), (1, 0))
    return [
        ("empty_hold", [], (64, 0)),
        (
            "zero_time_hold",
            [(maximum, 0, 0, maximum, 0, 4096, -4096, -4096, 4096)],
            (64, 0),
        ),
        ("zero_instrument_hold", [(0, 0, maximum, 0, 512, 4096, -4096, 0, 0)], (64, 0)),
        ("cancellation_two_hold", cancellation, (64, 0)),
        ("cancellation_512_hold", cancellation * 256, (64, 0)),
        ("exact_single_x", [exact], (64, 0)),
        (
            "exact_single_y",
            [algebraic_row(192, 128, 65536, 0, 512, (2, -1), (0, 1))],
            (64, 0),
        ),
        (
            "exact_negative_instrument",
            [algebraic_row(320, -384, 65536, 0, 256, (0, 0), (-4096, 4096))],
            (64, 0),
        ),
        ("positive_half", [(-7807, -1, 256, 0, 512, 1, 0, 1, 0)], (64, 0)),
        ("negative_half", [(-7807, 1, 256, 0, 512, 1, 0, 0, 1)], (64, 0)),
        ("upper_outside_half", [(-6911, -1537, 256, 0, 512, 1, 0, -1, 1)], (64, 0)),
        ("lower_clamp", [(-8064, 2048, 256, 0, 512, 1, 0, 1, -1)], (64, 0)),
        (
            "almost_cancelled_moments",
            [
                cancellation[0],
                (-maximum + 1, 0, -maximum + 1, 0, 512, 4096, 4096, 4096, 4096),
            ],
            (64, 0),
        ),
        (
            "max_det_negative_numerator_512",
            [(maximum, 0, -maximum, 0, 512, 4096, 4096, 4096, 4096)] * 512,
            (64, 0),
        ),
        ("max_det_other_signs_512", [cancellation[0]] * 512, (64, 0)),
        (
            "max_det_negative_rotation_512",
            [(maximum, 0, -maximum, 0, 512, 4096, -4096, 4096, -4096)] * 512,
            (64, 0),
        ),
        ("mixed_exact_512", mixed, (64, 0)),
        (
            "unchanged_candidate",
            [algebraic_row(64, 0, 65536, 0, 512, (0, 1), (1, 1))],
            (64, 0),
        ),
        ("alternate_prior", [exact], (512, -768)),
        ("empty_max_prior_hold", [], (512, 768)),
        (
            "smallest_time",
            [algebraic_row(192, 128, 65536, 0, 1, (1, 1), (1, -1))],
            (64, 0),
        ),
        (
            "zero_z_contributes_to_moments",
            [(65536, -65536, 0, 0, 512, 1, -1, 1, 1), exact],
            (64, 0),
        ),
        (
            "zero_drive_nonzero_instrument",
            [algebraic_row(192, 128, 65536, 0, 256, (0, 0), (1, 1))],
            (64, 0),
        ),
        ("mixed_exact_reversed_512", list(reversed(mixed)), (64, 0)),
    ]


def rejection_cases():
    maximum = 1 << 27
    row = (0, 0, 1, 0, 256, 1, 0, 0, 1)
    source = struct.pack(ROW_FORMAT, *row)
    workspace = struct.pack("<QHhI", 1, 64, 0, 1)
    cases = [
        ("short_workspace", source, workspace[:-1], 240),
        ("long_workspace", source, workspace + b"\x00", 240),
        ("count_513", source, struct.pack("<QHhI", 513, 64, 0, 1), 240),
        ("count_u64_max", source, struct.pack("<QHhI", (1 << 64) - 1, 64, 0, 1), 240),
        ("version_zero", source, struct.pack("<QHhI", 1, 64, 0, 0), 240),
        ("version_two", source, struct.pack("<QHhI", 1, 64, 0, 2), 240),
        ("short_source", source[:-1], workspace, 240),
        ("long_source", source + b"\x00", workspace, 240),
        ("legacy_22_byte_source", struct.pack("<iiiiHhh", *row[:7]), workspace, 240),
        ("short_output", source, workspace, 239),
        ("long_output", source, workspace, 241),
        ("lambda_below", source, struct.pack("<QHhI", 1, 63, 0, 1), 240),
        ("lambda_above", source, struct.pack("<QHhI", 1, 513, 0, 1), 240),
        ("omega_below", source, struct.pack("<QHhI", 1, 64, -769, 1), 240),
        ("omega_above", source, struct.pack("<QHhI", 1, 64, 769, 1), 240),
    ]
    invalid_rows = [
        ("h_component", (maximum + 1, 0, 1, 0, 256, 1, 0, 0, 1)),
        ("h_norm", (maximum, 1, 1, 0, 256, 1, 0, 0, 1)),
        ("z_component", (0, 0, maximum + 1, 0, 256, 1, 0, 0, 1)),
        ("z_norm", (0, 0, maximum, 1, 256, 1, 0, 0, 1)),
        ("time_above", (0, 0, 1, 0, 513, 1, 0, 0, 1)),
        ("time_u16_max", (0, 0, 1, 0, 65535, 1, 0, 0, 1)),
        ("drive_x_above", (0, 0, 1, 0, 256, 4097, 0, 0, 1)),
        ("drive_y_below", (0, 0, 1, 0, 256, 1, -4097, 0, 1)),
        ("instrument_x_above", (0, 0, 1, 0, 256, 1, 0, 4097, 1)),
        ("instrument_y_below", (0, 0, 1, 0, 256, 1, 0, 0, -4097)),
        ("h_signed32_min", (-(1 << 31), 0, 1, 0, 256, 1, 0, 0, 1)),
        ("z_negative_component", (0, 0, -maximum - 1, 0, 256, 1, 0, 0, 1)),
        ("z_signed32_max", (0, 0, (1 << 31) - 1, 0, 256, 1, 0, 0, 1)),
        ("drive_x_below", (0, 0, 1, 0, 256, -4097, 0, 0, 1)),
        ("drive_y_above", (0, 0, 1, 0, 256, 1, 4097, 0, 1)),
        ("instrument_x_below", (0, 0, 1, 0, 256, 1, 0, -4097, 1)),
        ("instrument_y_above", (0, 0, 1, 0, 256, 1, 0, 0, 4097)),
    ]
    cases.extend(
        (name, struct.pack(ROW_FORMAT, *bad), workspace, 240)
        for name, bad in invalid_rows
    )
    late_w = source * 511 + struct.pack(ROW_FORMAT, *invalid_rows[-1][1])
    late_z = source + struct.pack(ROW_FORMAT, *invalid_rows[3][1])
    cases.extend(
        [
            (
                "late_invalid_instrument_512",
                late_w,
                struct.pack("<QHhI", 512, 64, 0, 1),
                240,
            ),
            ("late_invalid_state_2", late_z, struct.pack("<QHhI", 2, 64, 0, 1), 240),
        ]
    )
    return cases


def ratio_cases():
    denominator = 1 << 133
    small = [1, -1, -3, 3, 127, 129, 1023, 1025, -1535, -1537, 1535, 1537]
    cases = [
        ("small_half_" + str(index), value, 2) for index, value in enumerate(small)
    ]
    cases += [("positive_third", 1, 3), ("negative_two_thirds", -2, 3)]
    for sign in (-1, 1):
        for offset in (-1, 0, 1):
            cases.append(
                (
                    f"wide_half_{sign}_{offset}",
                    sign * (64 * denominator + denominator // 2) + offset,
                    denominator,
                )
            )
    cases += [
        ("wide_positive_bound", 19 << 137, denominator),
        ("wide_negative_bound", -(19 << 137), denominator),
    ]
    return cases
