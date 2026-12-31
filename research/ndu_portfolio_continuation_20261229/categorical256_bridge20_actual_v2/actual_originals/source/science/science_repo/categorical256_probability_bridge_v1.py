"""Exact byte-vocabulary probability bridge; no model, solver, I/O or owner effects."""
from fractions import Fraction

CLASSES = 256
DENOMINATOR = 1 << 24
BASE_COUNT = 4096
INTEGER_BITS = 4096
ONE_WORD = 0x3FF0000000000000
HEX = frozenset("0123456789abcdef")


def _bound(value, work):
    bits = abs(value).bit_length()
    work["maximum_integer_bits"] = max(work["maximum_integer_bits"], bits)
    if type(value) is not int or bits > INTEGER_BITS:
        raise ValueError("bounded exact integer required")
    return value


def _checkpoint(checkpoint, work):
    work["checkpoint_entries"] += 1
    checkpoint()


def _row_integer(word, work):
    if (type(word) is not str or len(word) != 16
            or any(c not in HEX for c in word)):
        raise TypeError("sixteen lowercase hexadecimal binary64 digits required")
    raw = int(word, 16)
    if raw >> 63 or raw > ONE_WORD:
        raise ValueError("finite nonnegative word at most one required; negative zero rejected")
    exponent, fraction = (raw >> 52) & 2047, raw & ((1 << 52) - 1)
    work["words_validated"] += 1
    # Common exact denominator 2**1074; admitted exponents are at most 1023.
    integer = fraction if exponent == 0 else ((1 << 52) + fraction) << (exponent - 1)
    return _bound(integer, work)


def _descending_remainders(remainders, checkpoint, work):
    """Bottom-up stable merge; at most1793 comparisons and2048 assignments."""
    order = list(range(CLASSES))
    width = 1
    while width < CLASSES:
        merged = []
        for start in range(0, CLASSES, 2 * width):
            _checkpoint(checkpoint, work)
            left, right = start, start + width
            left_end, right_end = right, start + 2 * width
            while left < left_end and right < right_end:
                a, b = order[left], order[right]
                work["sort_comparisons"] += 1
                if (remainders[a] > remainders[b]
                        or (remainders[a] == remainders[b] and a < b)):
                    merged.append(a)
                    left += 1
                else:
                    merged.append(b)
                    right += 1
                work["sort_assignments"] += 1
            while left < left_end:
                merged.append(order[left])
                left += 1
                work["sort_assignments"] += 1
            while right < right_end:
                merged.append(order[right])
                right += 1
                work["sort_assignments"] += 1
        order = merged
        width *= 2
        work["sort_passes"] += 1
    if (len(order) != CLASSES or len(set(order)) != CLASSES
            or work["sort_comparisons"] > 1793
            or work["sort_assignments"] != 2048):
        raise ArithmeticError("fixed merge bounds violated")
    return tuple(order)


def quantize_words(words, *, work, checkpoint):
    """Normalize, mix1/16 uniform, and round one complete ordered byte-probability row.

    Caller owns a fresh work dict and the shared deadline callback. Partial work
    survives ordinary exceptions. This local row counter is not a global budget.
    A returned object is data, not an execution permission or source authentication.
    """
    if type(work) is not dict or work:
        raise TypeError("fresh caller-owned work dictionary required")
    work.update(schema="categorical256-bridge-work.v1", entered=1,
        words_validated=0, exact_divisions=0, sort_comparisons=0,
        sort_assignments=0, sort_passes=0, increments=0,
        checkpoint_entries=0, maximum_integer_bits=0, arithmetic_complete=False)
    if not callable(checkpoint):
        raise TypeError("caller deadline checkpoint required")
    _checkpoint(checkpoint, work)
    if type(words) is not tuple or len(words) != CLASSES:
        raise TypeError("one complete tuple of256 ordered byte-probability words required")
    integers = []
    for index, word in enumerate(words):
        if index % 16 == 0:
            _checkpoint(checkpoint, work)
        integers.append(_row_integer(word, work))
    total = _bound(sum(integers), work)
    if total <= 0:
        raise ValueError("source row has no positive mass")
    counts, remainders = [], []
    for index, integer in enumerate(integers):
        if index % 16 == 0:
            _checkpoint(checkpoint, work)
        # B*((15/16)*(integer/total)+1/4096)
        # =4096*(3840*integer+total)/total, all exactly integral before divmod.
        numerator = _bound(BASE_COUNT * _bound(3840 * integer + total, work), work)
        work["exact_divisions"] += 1
        count, remainder = divmod(numerator, total)
        counts.append(count)
        remainders.append(remainder)
    remaining = DENOMINATOR - sum(counts)
    if not 0 <= remaining < CLASSES or any(c < BASE_COUNT for c in counts):
        raise ArithmeticError("largest-remainder preconditions violated")
    order = _descending_remainders(tuple(remainders), checkpoint, work)
    for index in order[:remaining]:
        counts[index] += 1
        work["increments"] += 1
    if (sum(counts) != DENOMINATOR or min(counts) < BASE_COUNT
            or max(counts) > DENOMINATOR or max(c.bit_length() for c in counts) > 25):
        raise ArithmeticError("normalized fixed-floor output violated")
    normalized_sum = Fraction(total, 1 << 1074)
    result = dict(schema="categorical256-probability-bridge.v1",
        label_axis="byte-index-0-through-255", source_binary64_words=words,
        exact_source_sum=(str(normalized_sum.numerator), str(normalized_sum.denominator)),
        uniform_alpha=("1", "16"), probability_floor=("1", "4096"),
        counts=tuple(counts), denominator=DENOMINATOR,
        remainder_increments=remaining,
        remainder_tie_rule="descending exact remainder; lower label index first",
        probability_error_inf_bound=("1", str(DENOMINATOR)),
        probability_error_l1_bound=("1", "65536"),
        mixture_log_error_bound=("1", "4096"),
        error_comparison="exactly normalized and uniform-mixed source words",
        model_real_arithmetic_error_bound=None, natural_calibration_error_bound=None,
        owner_execution_permission="DENY_ALL")
    work["arithmetic_complete"] = True
    _checkpoint(checkpoint, work)
    result["work"] = dict(work)
    return result
