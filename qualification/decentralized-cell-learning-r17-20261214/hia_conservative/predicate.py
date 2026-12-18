"""Deliberately conservative, comparison-only two-norm sufficient gate."""
U64_MAX = (1 << 64) - 1
M_MIN = 1 << 16
M_MAX = 1 << 28
NORM_MAX = (1 << 31) - 1


def validate_u64(values):
    if any(type(value) is not int or not 0 <= value <= U64_MAX for value in values):
        raise ValueError('six unsigned 64-bit integer arguments required')


def conservative_gate(m, h, ua_hi, ua_lo, ub_hi, ub_lo):
    validate_u64((m, h, ua_hi, ua_lo, ub_hi, ub_lo))
    return (M_MIN <= m <= M_MAX and 1 <= h <= 128
            and ua_hi == 0 and ub_hi == 0
            and ua_lo <= NORM_MAX and ub_lo <= NORM_MAX)


def refusal_reasons(m, h, ua_hi, ua_lo, ub_hi, ub_lo):
    validate_u64((m, h, ua_hi, ua_lo, ub_hi, ub_lo))
    conditions = (
        ('gap_below_minimum', m < M_MIN), ('gap_above_maximum', m > M_MAX),
        ('query_norm_below_minimum', h < 1), ('query_norm_above_maximum', h > 128),
        ('left_high_limb_nonzero', ua_hi != 0), ('right_high_limb_nonzero', ub_hi != 0),
        ('left_norm_above_cap', ua_lo > NORM_MAX), ('right_norm_above_cap', ub_lo > NORM_MAX))
    return [name for name, failed in conditions if failed]
