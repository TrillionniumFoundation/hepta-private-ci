"""Two pinned definition bodies; no call on import."""
from fractions import Fraction as Q
MAX_F32_WORD = 0x7f7fffff
def need(ok, code):
    if not ok: raise ValueError(code)

def nonnegative_f32_value(word):
    need(type(word) is int and 0 <= word <= MAX_F32_WORD, "FINITE_NONNEGATIVE_F32_WORD")
    exponent, mantissa = (word >> 23) & 255, word & 0x7fffff
    if exponent:
        mantissa += 1 << 23
    shift = -149 if exponent == 0 else exponent - 150
    return Q(mantissa << shift) if shift >= 0 else Q(mantissa, 1 << (-shift))

def nearest_even_half_word(value):
    """Exact nearest-even word on [0, largest finite F32], without float casts.

    Domain restriction rejects all values above the largest finite number,
    including values for which another IEEE overflow contract might round finite.
    """
    need(type(value) is Q and 0 <= value <= nonnegative_f32_value(MAX_F32_WORD),
         "BOUNDED_NONNEGATIVE_HALF_VALUE")
    low, high = 0, MAX_F32_WORD + 1
    comparisons = 0
    while low < high:
        mid = (low + high) // 2
        comparisons += 1
        if nonnegative_f32_value(mid) < value:
            low = mid + 1
        else:
            high = mid
    right = low
    rv = nonnegative_f32_value(right)
    if rv == value or right == 0:
        chosen, tie = right, False
    else:
        left = right - 1
        lv = nonnegative_f32_value(left)
        dl, dr = value - lv, rv - value
        tie = dl == dr
        chosen = left if dl < dr or (tie and (left & 1) == 0) else right
    decoded = nonnegative_f32_value(chosen)
    return {"word": chosen, "value": decoded, "half_value_error": decoded - value,
            "nearest_even_tie": tie, "binary_search_comparisons": comparisons}
