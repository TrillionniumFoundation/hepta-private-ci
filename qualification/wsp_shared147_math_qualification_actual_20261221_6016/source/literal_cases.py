"""New hand-derived vectors. No target is called to make expected values.

The exact integer constants are materialized only inside the future functional
run. Expected ranks are literal hexadecimal integers, not target codec outputs.
"""

PROJECTION_IDS = (
    "zero_open_closed", "positive_half_subnormal", "negative_half_subnormal",
    "below_minimum_normal_midpoint", "one_open_closed", "below_one_midpoint",
    "above_one_midpoint", "one_third", "negative_one_third",
    "maximum_finite_open_closed", "negative_maximum_finite_open_closed",
    "huge_positive_range_first", "huge_negative_range_first",
    "maximum_allowed_denominator", "minimum_normal_open_closed",
    "minimum_subnormal_open_closed")
OTHER_IDS = ("shared_zero_threshold_and_zero_hidden",
             "shared_strict_threshold_negative_hidden",
             "shared_nonzero_prefix_suffix_and_bias",
             "bounded_halfline_membership", "declared_input_bounds")


def projection_cases():
    # Each expected tuple is (ceil>=, ceil>, floor<=, floor<).
    maximum = ((1 << 24) - 1) << 104
    return (
        (PROJECTION_IDS[0], 0, 1,
         (0x7f7fffff, 0x7f800000, 0x7f7fffff, 0x7f7ffffe)),
        (PROJECTION_IDS[1], 1, 1 << 150,
         (0x7f800000, 0x7f800000, 0x7f7fffff, 0x7f7fffff)),
        (PROJECTION_IDS[2], -1, 1 << 150,
         (0x7f7fffff, 0x7f7fffff, 0x7f7ffffe, 0x7f7ffffe)),
        (PROJECTION_IDS[3], (1 << 24) - 1, 1 << 150,
         (0x7fffffff, 0x7fffffff, 0x7ffffffe, 0x7ffffffe)),
        (PROJECTION_IDS[4], 1, 1,
         (0xbeffffff, 0xbf000000, 0xbeffffff, 0xbefffffe)),
        (PROJECTION_IDS[5], (1 << 25) - 1, 1 << 25,
         (0xbeffffff, 0xbeffffff, 0xbefffffe, 0xbefffffe)),
        (PROJECTION_IDS[6], (1 << 24) + 1, 1 << 24,
         (0xbf000000, 0xbf000000, 0xbeffffff, 0xbeffffff)),
        (PROJECTION_IDS[7], 1, 3,
         (0xbe2aaaaa, 0xbe2aaaaa, 0xbe2aaaa9, 0xbe2aaaa9)),
        (PROJECTION_IDS[8], -1, 3,
         (0x40d55555, 0x40d55555, 0x40d55554, 0x40d55554)),
        (PROJECTION_IDS[9], maximum, 1,
         (0xfefffffe, 0xfeffffff, 0xfefffffe, 0xfefffffd)),
        (PROJECTION_IDS[10], -maximum, 1,
         (0, 1, 0, -1)),
        (PROJECTION_IDS[11], 1 << 1616, 1,
         (0xfeffffff, 0xfeffffff, 0xfefffffe, 0xfefffffe)),
        (PROJECTION_IDS[12], -(1 << 1616), 1,
         (0, 0, -1, -1)),
        (PROJECTION_IDS[13], 1, 1 << 1075,
         (0x7f800000, 0x7f800000, 0x7f7fffff, 0x7f7fffff)),
        (PROJECTION_IDS[14], 1, 1 << 126,
         (0x7fffffff, 0x80000000, 0x7fffffff, 0x7ffffffe)),
        (PROJECTION_IDS[15], 1, 1 << 149,
         (0x7f800000, 0x7f800001, 0x7f800000, 0x7f7fffff)),
    )
