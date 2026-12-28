"""Source-only exact quality cache for an ALREADY emitted full ASCII family.

No model, codec, target loader, sampler, or release authority is implemented.
The caller must bind all 94 actual decoded outputs to their sealed payloads
and the input-only position. This kernel consumes those complete returns.
It does not pretend to have called the old quality function 94 times.
"""
from fractions import Fraction

ASCII = tuple(range(33, 127))
MAX_TEXT_BYTES = 63
PROFILE = "ndu.ascii94.exact-substitution-quality-cache.v1"


def _decoded(value, name):
    if (type(value) is not tuple or len(value) != 3 or value[0] is not True
            or type(value[1]) is not tuple or len(value[1]) > MAX_TEXT_BYTES
            or any(type(x) is not int or not 0 <= x <= 255 for x in value[1])
            or value[2] != "ok"):
        raise ValueError(name + ": complete original valid byte-decoder return")
    # Revalidate the actual finite byte domain; no target-derived support.
    bytes(value[1]).decode("utf-8", "strict")
    return value[1]


def _rows(left, right):
    """The exact original unit-cost Levenshtein recurrence, all rows retained."""
    result = [tuple(range(len(right) + 1))]
    for i, x in enumerate(left, 1):
        row = [i]
        previous = result[-1]
        for j, y in enumerate(right, 1):
            row.append(min(row[-1] + 1, previous[j] + 1,
                           previous[j - 1] + (x != y)))
        result.append(tuple(row))
    return tuple(result)


def quality_table(decoded_outputs, target_decoded, position):
    """Exact text qualities for 94 actual single-byte substitutions.

    No caller-origin or generation-seal claim is inferred here. The 94 inputs
    must be the actual retained decoder returns in ASCII 33..126 order.
    The target is an already released OLD development target, not a selector.
    The two dynamic-programming tables plus every candidate distance are
    returned, so a saved-data reader can verify the complete finite kernel.
    """
    if (type(decoded_outputs) is not tuple or len(decoded_outputs) != 94
            or type(position) is not int):
        raise ValueError("Complete fixed 94-family and explicit input-only position")
    outputs = tuple(_decoded(x, "Generated text") for x in decoded_outputs)
    target = _decoded(target_decoded, "Already released target")
    base = outputs[0]
    if not 0 <= position < len(base):
        raise ValueError("Selected input byte is inside the actual fixed extent")
    for character, value in zip(ASCII, outputs):
        if (len(value) != len(base) or value[position] != character
                or value[:position] != base[:position]
                or value[position + 1:] != base[position + 1:]):
            raise ValueError("All and only the declared byte changes across actual outputs")

    prefix_rows = _rows(base[:position], target)
    suffix_reverse_rows = _rows(tuple(reversed(base[position + 1:])),
                                tuple(reversed(target)))
    prefix = prefix_rows[-1]
    # suffix[j] = distance(base[position+1:], target[j:]).
    m = len(target)
    suffix = tuple(suffix_reverse_rows[-1][m - j] for j in range(m + 1))
    deletion_candidates = tuple(prefix[j] + 1 + suffix[j] for j in range(m + 1))
    diagonal_bases = tuple(prefix[j] + suffix[j + 1] for j in range(m))
    delete_best = min(deletion_candidates)
    distances = tuple(min((delete_best, *(diagonal_bases[j] + (character != target[j])
                                          for j in range(m))))
                      for character in ASCII)
    denominator = max(1, len(base), m)
    if any(type(d) is not int or not 0 <= d <= denominator for d in distances):
        raise ArithmeticError("Exact Levenshtein domain closure")
    qualities = tuple(1 - Fraction(d, denominator) for d in distances)

    # At most 63 target bytes, fewer than the 94 supported ASCII characters.
    # This diagnostic is post-release; it never changes the fixed support.
    absent = tuple(c for c in ASCII if c not in target)
    if not absent:
        raise ArithmeticError("The frozen extent implies an absent supported character")
    unmatched_distance = (delete_best if not diagonal_bases
                          else min(delete_best, 1 + min(diagonal_bases)))
    ascii_matches = tuple(diagonal_bases[j] for j in range(m) if target[j] in ASCII)
    nonconstant_by_frontier = bool(ascii_matches and min(ascii_matches) < unmatched_distance)
    nonconstant_by_table = len(set(distances)) > 1
    if (nonconstant_by_frontier != nonconstant_by_table
            or any(distances[c - 33] != unmatched_distance for c in absent)):
        raise ArithmeticError("Complete fixed-support zero-signal criterion")
    return {"schema": PROFILE, "ascii": ASCII, "position": position,
            "source_length": len(base), "target_length": m,
            "prefix_rows": prefix_rows, "suffix_reverse_rows": suffix_reverse_rows,
            "prefix_frontier": prefix, "suffix_frontier": suffix,
            "deletion_candidates": deletion_candidates, "diagonal_bases": diagonal_bases,
            "distances": distances, "denominator": denominator, "qualities": qualities,
            "absent_supported_characters": absent,
            "unmatched_distance": unmatched_distance,
            "text_quality_nonconstant": nonconstant_by_table,
            "dp_cells": (len(base) - 1) * m,
            "candidate_diagonal_tests": 94 * m,
            "original_codec_quality_calls_claimed": 0,
            "support_selected_from_target": False,
            "hard_codec_gradient_claimed": False}


def joint_table(text_table, original_numeric_qualities, original_base_hard):
    """Reuses the SAME node's original complete I/A/V hard return.

    original_base_hard must be the actual original media.exact_reward return
    for ASCII 33, whose generation/release origin remains a caller obligation.
    The first entry is checked against it; the other 93 are this new exact
    kernel's values, not fabricated old media.exact_reward returns.
    """
    if (type(text_table) is not dict or text_table.get("schema") != PROFILE
            or text_table.get("ascii") != ASCII
            or type(text_table.get("qualities")) is not tuple
            or len(text_table["qualities"]) != 94):
        raise ValueError("Complete exact text-table return")
    if (type(original_numeric_qualities) is not tuple or len(original_numeric_qualities) != 3
            or any(type(q) is not Fraction or not 0 <= q <= 1
                   or max(q.numerator.bit_length(), q.denominator.bit_length()) > 64
                   for q in original_numeric_qualities)):
        raise ValueError("Three original exact I/A/V qualities, each within the 64-bit rational gate")
    qualities = text_table["qualities"]
    denominator = text_table.get("denominator")
    distances = text_table.get("distances")
    if (type(denominator) is not int or not 1 <= denominator <= 63
            or type(distances) is not tuple or len(distances) != 94
            or any(type(d) is not int or not 0 <= d <= denominator for d in distances)
            or any(type(q) is not Fraction or q != 1 - Fraction(d, denominator)
                   for q, d in zip(qualities, distances))
            or type(text_table.get("text_quality_nonconstant")) is not bool
            or text_table["text_quality_nonconstant"] != (len(set(qualities)) > 1)):
        raise ValueError("Exact 94 text qualities with the frozen finite integer denominator")
    rows = tuple((q, *original_numeric_qualities) for q in qualities)
    joints = tuple(sum(row, Fraction()) / 8 + min(row) / 2 for row in rows)
    if (type(original_base_hard) is not dict
            or original_base_hard.get("per_modality") != rows[0]
            or original_base_hard.get("joint") != joints[0]
            or original_base_hard.get("quality_is_exact_rational") is not True
            or original_base_hard.get("soft_gradient_claimed") is not False
            or original_base_hard.get("objective") != "mean(quality)/2+min(quality)/2"):
        raise ValueError("Complete original ASCII33 hard return must match the cache anchor")
    return {"schema": PROFILE + ".joint", "ascii": ASCII,
            "per_modality": rows, "joint": joints,
            "original_numeric_qualities": original_numeric_qualities,
            "original_base_hard": original_base_hard,
            "text_quality_nonconstant": text_table["text_quality_nonconstant"],
            "joint_quality_nonconstant": len(set(joints)) > 1,
            "original_complete_hard_calls_claimed": 1,
            "new_exact_table_calls": 1, "fees_added_here": Fraction(),
            "support_selected_from_target": False, "hard_codec_gradient_claimed": False}
