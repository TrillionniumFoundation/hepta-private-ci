"""Exact full-row diagnostics for the new matched experiment. No model imports.

The original V5 early outside-identity rejection is preserved in its source.
This new module always computes a finite full-vocabulary difference before
reporting independent identity, tolerance and argmax predicates.
"""
from fractions import Fraction
import hashlib
import struct

V, D = 50304, 128
DEN = 1 << 149
ROWS = (0, 2502, 4797)
MAX_PAIRS = 176
MAX_COORDINATES = MAX_PAIRS * V + 176 * D


def require(ok, code):
    if not ok:
        raise ValueError(code)


def tick(work, key, count=1):
    work[key] = work.get(key, 0) + count


def f32_units(word):
    exponent = (word >> 23) & 255
    fraction = word & 0x7fffff
    require(exponent != 255, "NONFINITE_F32_METRIC_INPUT")
    magnitude = fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent - 1)
    return -magnitude if word >> 31 else magnitude


def rational(n, d):
    x = Fraction(n, d)
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}


def row_difference(before, after, work, *, width=V, excluded=()):
    require(type(before) is bytes and type(after) is bytes and
            width in (D, V) and len(before) == len(after) == 4 * width,
            "EXACT_ROW_BYTE_SHAPE")
    require(type(excluded) is tuple and len(set(excluded)) == len(excluded) and
            all(type(i) is int and 0 <= i < width for i in excluded), "EXCLUDED_COORDINATES")
    require(work.get("coordinate_differences", 0) + width <= MAX_COORDINATES,
            "EXACT_METRIC_WORK_CAP")
    tick(work, "row_pairs_attempted")
    excluded_set = set(excluded)
    full_max = kept_max = 0
    low = high = None
    changed = kept_changed = 0
    before_best = after_best = None
    before_argmax = after_argmax = None
    for index, ((left,), (right,)) in enumerate(zip(
            struct.iter_unpack("<I", before), struct.iter_unpack("<I", after))):
        tick(work, "f32_word_decodes_attempted", 2)
        a, b = f32_units(left), f32_units(right)
        tick(work, "f32_word_decodes_returned", 2)
        difference = b - a
        tick(work, "coordinate_differences")
        magnitude = abs(difference)
        full_max = max(full_max, magnitude)
        low = difference if low is None else min(low, difference)
        high = difference if high is None else max(high, difference)
        changed += int(left != right)
        if index not in excluded_set:
            kept_max = max(kept_max, magnitude)
            kept_changed += int(left != right)
        if before_best is None or a > before_best:
            before_best, before_argmax = a, index
        if after_best is None or b > after_best:
            after_best, after_argmax = b, index
    require(low is not None and high is not None, "NONEMPTY_EXACT_ROW")
    tick(work, "row_pairs_returned")
    threshold = full_max * 5000 <= DEN
    same = before_argmax == after_argmax
    return {"width": width, "before_sha256": hashlib.sha256(before).hexdigest(),
            "after_sha256": hashlib.sha256(after).hexdigest(),
            "full_bitwise_equal": changed == 0,
            "changed_bit_patterns": changed, "excluded_indices": list(excluded),
            "unexcluded_bitwise_equal": kept_changed == 0,
            "changed_unexcluded_bit_patterns": kept_changed,
            "max_abs_difference_exact": rational(full_max, DEN),
            "unexcluded_max_abs_difference_exact": rational(kept_max, DEN),
            "minimum_signed_difference_exact": rational(low, DEN),
            "maximum_signed_difference_exact": rational(high, DEN),
            "max_difference_at_most_1_over_5000": threshold,
            "argmax_unchanged": same, "before_argmax": before_argmax,
            "after_argmax": after_argmax,
            "parent_to_candidate_kl_upper_exact": rational((high - low) ** 2, 8 * DEN * DEN),
            "kl_upper_scope": "all-coordinate finite native-logit oscillation bound at temperature one",
            "exact_max_was_computed": True,
            "passed": threshold and same}


def matched_pair(parent, candidate, work):
    logits = row_difference(parent["logits"].tobytes(order="C"),
                            candidate["logits"].tobytes(order="C"), work,
                            excluded=ROWS)
    hidden = row_difference(parent["hidden"].tobytes(order="C"),
                            candidate["hidden"].tobytes(order="C"), work, width=D)
    return {"parent_call_id": parent["call_id"], "candidate_call_id": candidate["call_id"],
            "same_input_ids": parent["record"]["input_ids"] == candidate["record"]["input_ids"],
            "hidden": hidden, "logits": logits,
            "same_raw_hidden": hidden["full_bitwise_equal"],
            "same_unedited_logits": logits["unexcluded_bitwise_equal"],
            "full_parent_logit_identity": logits["full_bitwise_equal"]}


def historical_drift(gold_hidden, gold_logits, actual, work, *, full_parent):
    hidden = row_difference(gold_hidden.tobytes(order="C"),
                            actual["hidden"].tobytes(order="C"), work, width=D)
    logits = row_difference(gold_logits.tobytes(order="C"),
                            actual["logits"].tobytes(order="C"), work, excluded=ROWS)
    return {"hidden": hidden, "logits": logits,
            "historical_full_parent_reference": bool(full_parent),
            "historical_edited_values_are_a_gate": bool(full_parent),
            "historical_bitwise_gate": hidden["full_bitwise_equal"] and
                logits["unexcluded_bitwise_equal"] and
                (not full_parent or logits["full_bitwise_equal"]),
            "retained_as_independent_adverse_or_positive_evidence": True,
            "historical_full_logit_difference_scope":
                "parent baseline" if full_parent else
                "historical shared-W1 output; edited-coordinate drift is not a parent effect"}
