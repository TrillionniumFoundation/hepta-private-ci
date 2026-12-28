"""Source-only exact rational half-line projection onto finite F32 ranks.

Only integer operations. No rank search, host float, input load, or candidate
generation. The range gate deliberately precedes every large numerator shift.
"""
from planning_contracts import EMPTY, HalfLine, K32, MAX_RANK, RankInterval, need

SIGN32 = 1 << 31
MAX_FINITE_VALUE = ((1 << 24) - 1) << 104
MAGNITUDE_BITS = 1664


def _bounded(value):
    need(type(value) is int and abs(value).bit_length() <= MAGNITUDE_BITS,
         "26 limbs of magnitude plus an independent sign")
    return value


def rank_word(rank):
    need(type(rank) is int and 0 <= rank <= MAX_RANK, "finite numeric F32 rank")
    return SIGN32 | (K32 - rank) if rank < K32 else rank - K32


def _word_rank(word):
    need(type(word) is int and 0 <= word < 1 << 32 and
         (word & 0x7f800000) != 0x7f800000, "finite F32 word")
    magnitude = word & 0x7fffffff
    return K32 - magnitude if word & SIGN32 else K32 + magnitude


def word_units149(word):
    """Exact signed value multiplied by 2^149; both zero words map to zero."""
    _word_rank(word)
    exponent = (word >> 23) & 255
    fraction = word & ((1 << 23) - 1)
    units = fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent - 1)
    return -units if word & SIGN32 else units


def selected_storage_word(rank, original_parent_word):
    """Storage convention only; this compiler never chooses a candidate rank."""
    _word_rank(original_parent_word)
    word = rank_word(rank)
    if rank == K32 and (original_parent_word & 0x7fffffff) == 0:
        return original_parent_word
    return word


def _pack_positive_grid(significand, shift):
    need(type(significand) is int and 0 <= significand <= 1 << 24,
         "24-bit quotient or the single upward carry")
    need(-149 <= shift <= 104, "finite F32 grid exponent")
    if significand == 0:
        return 0
    if shift == -149 and significand < 1 << 23:
        return significand
    if significand == 1 << 24:
        significand >>= 1
        shift += 1
    need(1 << 23 <= significand < 1 << 24, "normalized positive significand")
    encoded_exponent = shift + 150
    need(1 <= encoded_exponent <= 254, "finite normal F32 packing")
    return (encoded_exponent << 23) | (significand - (1 << 23))


def _positive_floor_and_ceil(numerator, denominator, work):
    """Requires 0 < N/D <= maxF32, after the caller's exact range gate."""
    need(numerator > 0 and denominator > 0 and
         numerator <= MAX_FINITE_VALUE * denominator, "positive range-gated ratio")
    work.hit("f32_min_subnormal_comparisons")
    if _bounded(numerator << 149) < denominator:
        return 0, 1
    exponent = numerator.bit_length() - denominator.bit_length()
    work.hit("f32_binade_selections")
    if exponent >= 0:
        below = numerator < _bounded(denominator << exponent)
    else:
        below = _bounded(numerator << -exponent) < denominator
    if below:
        exponent -= 1
    need(-149 <= exponent <= 127, "range-gated exact floor log2")
    shift = max(exponent - 23, -149)
    if shift >= 0:
        dividend, divisor = numerator, _bounded(denominator << shift)
    else:
        dividend, divisor = _bounded(numerator << -shift), denominator
    work.hit("f32_small_quotient_divisions")
    quotient, remainder = divmod(dividend, divisor)
    need(0 <= quotient < 1 << 24 and 0 <= remainder < divisor,
         "at most24 quotient bits with an exact retained remainder")
    lower = _pack_positive_grid(quotient, shift)
    upper = _pack_positive_grid(quotient + (remainder != 0), shift)
    return lower, upper


def ceil_rank(numerator, denominator, closed, work):
    """Least finite rank satisfying w >= N/D (closed) or w > N/D (open).

    MAX_RANK+1 means no finite word. Outside-range comparisons occur before
    any numerator left shift, which is required for the stated limb bound.
    """
    need(type(numerator) is int and abs(numerator).bit_length() <= 1617,
         "bounded inverse numerator")
    need(type(denominator) is int and 0 < denominator <= 1 << 1075,
         "bounded positive inverse denominator")
    need(type(closed) is bool, "explicit lower-cut closure")
    _bounded(numerator)
    maximum_scaled = _bounded(MAX_FINITE_VALUE * denominator)
    work.hit("f32_range_comparisons", 2)
    if numerator < -maximum_scaled:
        return 0
    if numerator > maximum_scaled:
        return MAX_RANK + 1
    if numerator == 0:
        rank = K32
    elif numerator > 0:
        _, upper = _positive_floor_and_ceil(numerator, denominator, work)
        rank = _word_rank(upper)
    else:
        lower, _ = _positive_floor_and_ceil(-numerator, denominator, work)
        rank = _word_rank(SIGN32 | lower)
    if not closed:
        work.hit("f32_strict_cut_equality_checks")
        left = _bounded(word_units149(rank_word(rank)) * denominator)
        right = _bounded(numerator << 149)
        if left == right:
            rank += 1
    return rank


def floor_rank(numerator, denominator, closed, work):
    """Greatest finite rank satisfying w <= N/D or w < N/D; -1 if absent."""
    return MAX_RANK - ceil_rank(-numerator, denominator, closed, work)


def intersect(left, right):
    if left.empty or right.empty:
        return EMPTY
    lower, upper = max(left.lower, right.lower), min(left.upper, right.upper)
    return EMPTY if lower > upper else RankInterval(lower, upper)


def project(cut: HalfLine, domain: RankInterval, work):
    need(not domain.empty, "a previously admitted nonempty geometric family")
    work.hit("f32_halfline_projections")
    if cut.direction == "GE":
        boundary = ceil_rank(cut.numerator, cut.denominator, cut.closed, work)
        return intersect(domain, RankInterval(boundary, MAX_RANK))
    boundary = floor_rank(cut.numerator, cut.denominator, cut.closed, work)
    return intersect(domain, RankInterval(0, boundary))


def halfline_complement(domain: RankInterval, winning: RankInterval):
    need(not domain.empty, "nonempty original geometric domain")
    if winning.empty:
        return domain
    need(domain.lower <= winning.lower <= winning.upper <= domain.upper,
         "winning interval is a subset of the original domain")
    if winning == domain:
        return EMPTY
    need(winning.lower == domain.lower or winning.upper == domain.upper,
         "single oriented half-line, not an arbitrary middle interval")
    if winning.lower == domain.lower:
        return RankInterval(winning.upper + 1, domain.upper)
    return RankInterval(domain.lower, winning.lower - 1)
