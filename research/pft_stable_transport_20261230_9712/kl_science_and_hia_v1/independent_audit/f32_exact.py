"""Read finite IEEE binary32 evidence using integer units of 2**-149.
No numerical libraries or model code. Trusted Python, not a hostile-code sandbox.
"""
from fractions import Fraction
import sys

SCALE = 1 << 149


def require(value, code):
    if not value:
        raise ValueError(code)


def qrecord(numerator, denominator=SCALE):
    value = Fraction(numerator, denominator)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def units(word):
    require(type(word) is int and 0 <= word < 2**32, "f32_word_range")
    exponent, fraction = (word >> 23) & 255, word & 0x7fffff
    require(exponent != 255, "nonfinite_f32_word")
    value = fraction if exponent == 0 else (0x800000 | fraction) << (exponent - 1)
    return -value if word >> 31 else value


def order(word):
    magnitude = word & 0x7fffffff
    return -magnitude if word >> 31 else magnitude


def words(raw):
    require(sys.byteorder == "little" and len(raw) % 4 == 0, "f32_storage_endian_or_length")
    return memoryview(raw).cast("I")


def scan(raw, target, edited, trace):
    scores = words(raw)
    require(len(scores) >= 2, "logit_width")
    require(target is None or type(target) is int and 0 <= target < len(scores), "logit_target")
    require(len(set(edited)) == len(edited) and all(type(j) is int and 0 <= j < len(scores) for j in edited), "edited_set")
    require(target is None or target in edited, "target_not_edited")
    selected = competitor = outside = None
    selected_order = competitor_order = outside_order = None
    edited_set, inspected = set(edited), 0
    try:
        for index, word in enumerate(scores):
            inspected += 1
            require((word & 0x7f800000) != 0x7f800000, "nonfinite_logit")
            key = order(word)
            if selected is None or key > selected_order:
                selected, selected_order = index, key
            if index != target and (competitor is None or key > competitor_order):
                competitor, competitor_order = index, key
            if index not in edited_set and (outside is None or key > outside_order):
                outside, outside_order = index, key
    finally:
        trace["f32_logit_words_inspected"] += inspected
    result = {"argmax": selected}
    if target is not None:
        candidates = ([outside] if outside is not None else []) + [j for j in edited if j != target]
        require(candidates, "empty_compressed_competitor")
        compressed = max(units(scores[j]) for j in candidates)
        gap = units(scores[target]) - units(scores[competitor])
        require(compressed == units(scores[competitor]), "compressed_full_competitor_mismatch")
        result.update(target=target, competitor=competitor, margin_exact=qrecord(gap),
                      margin_at_least_one=gap >= SCALE,
                      compressed_margin_exactly_matches=True)
    return result


def difference(before, after, edited, trace):
    require(len(before) == len(after), "pair_payload_length")
    a, b = words(before), words(after)
    require(len(set(edited)) == len(edited) and len(edited) < len(a)
            and all(type(j) is int and 0 <= j < len(a) for j in edited), "outside_edited_set_required")
    edited_set, maximum, changed, unedited, inspected = set(edited), 0, 0, 0, 0
    lower = upper = None
    signed_edits = {}
    try:
        for index, (left, right) in enumerate(zip(a, b)):
            inspected += 1
            require((left & 0x7f800000) != 0x7f800000 and (right & 0x7f800000) != 0x7f800000, "nonfinite_logit_pair")
            if left != right:
                changed += 1
                unedited += index not in edited_set
                delta = units(right) - units(left)
                maximum = max(maximum, abs(delta))
                lower = delta if lower is None else min(lower, delta)
                upper = delta if upper is None else max(upper, delta)
                if index in edited_set:
                    signed_edits[str(index)] = qrecord(delta)
    finally:
        trace["paired_logit_coordinates_inspected"] += inspected
    if changed < len(a) or lower is None:
        lower = 0 if lower is None else min(lower, 0)
        upper = 0 if upper is None else max(upper, 0)
    for index in edited:
        signed_edits.setdefault(str(index), qrecord(0))
    return {"changed_logit_bit_patterns": changed,
            "unedited_logit_bit_patterns_changed": unedited,
            "max_abs_difference_exact": qrecord(maximum),
            "max_difference_at_most_1_over_5000": maximum * 5000 <= SCALE,
            "edited_signed_differences_exact": signed_edits,
            "difference_min_exact": qrecord(lower), "difference_max_exact": qrecord(upper),
            "oscillation_exact_if_unedited_unchanged": qrecord(upper - lower),
            "parent_to_candidate_kl_upper_bound_exact": qrecord((upper - lower)**2, 8*SCALE*SCALE),
            "kl_scope": "exact softmax of stored finite logits; Hoeffding oscillation bound, not empirical float KL"}


def norm_squared(before, after, trace):
    require(len(before) == len(after), "norm_pair_payload_length")
    total, changed, inspected = 0, 0, 0
    try:
        for left, right in zip(words(before), words(after)):
            inspected += 1
            delta = units(right) - units(left)
            total += delta * delta
            changed += left != right
    finally:
        trace["stored_write_coordinates_inspected"] += inspected
    return {"squared_norm_exact": qrecord(total, SCALE*SCALE),
            "coordinates": inspected, "changed_bit_patterns": changed}


def finite_vector(raw, trace):
    inspected = 0
    try:
        for word in words(raw):
            inspected += 1
            require((word & 0x7f800000) != 0x7f800000, "nonfinite_hidden")
    finally:
        trace["hidden_words_inspected"] += inspected
