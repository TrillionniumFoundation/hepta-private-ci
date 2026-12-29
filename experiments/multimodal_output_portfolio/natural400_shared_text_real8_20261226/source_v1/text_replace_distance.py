"""Exact byte-Levenshtein costs for all ASCII replacements at one position.

Pure bounded integer code. No files, model, codec, target acquisition or exp.
The caller retains a request before the call and the complete return before
using its values. A returned dictionary is data, not an authenticated owner.
"""
ASCII = tuple(range(33, 127))
MAX_BYTES = 63
SCHEMA = "natural400.fixed-text-replacement.distances.v1"


def _last_row(source, target):
    previous = list(range(len(target) + 1))
    cells = 0
    for i, left in enumerate(source, 1):
        row = [i]
        for k, right in enumerate(target, 1):
            row.append(min(row[-1] + 1, previous[k] + 1,
                           previous[k - 1] + (left != right)))
            cells += 1
        previous = row
    return tuple(previous), cells


def _minimum(delete_min, diagonal_min, matching_min):
    choices = [delete_min]
    if diagonal_min is not None:
        choices.append(1 + diagonal_min)
    if matching_min is not None:
        choices.append(matching_min)
    return min(choices)


def replacement_table(source, target, position):
    """Return P, S, A, B, B_a and all94 exact distances.

    source and target are raw bytes, not Unicode code points. They need not
    have equal lengths. This kernel also accepts byte strings that are not
    UTF-8; the natural profile checks UTF-8 and visible-copy separately.
    None denotes the minimum over an empty set, never a finite sentinel.
    """
    if type(source) is not bytes or type(target) is not bytes:
        raise TypeError("Exact immutable byte strings required")
    if not 1 <= len(source) <= MAX_BYTES or len(target) > MAX_BYTES:
        raise ValueError("Nonempty bounded source and bounded target")
    if type(position) is not int or not 0 <= position < len(source):
        raise ValueError("Exact integer source byte position")
    prefix, prefix_cells = _last_row(source[:position], target)
    reversed_row, suffix_cells = _last_row(source[position + 1:][::-1],
                                         target[::-1])
    suffix = tuple(reversed_row[len(target) - k]
                   for k in range(len(target) + 1))
    deletion_costs = tuple(prefix[k] + 1 + suffix[k]
                           for k in range(len(target) + 1))
    diagonal_costs = tuple(prefix[k] + suffix[k + 1]
                           for k in range(len(target)))
    delete_min = min(deletion_costs)
    diagonal_min = min(diagonal_costs) if diagonal_costs else None
    matching = {}
    for k, byte in enumerate(target):
        value = diagonal_costs[k]
        if byte not in matching or value < matching[byte]:
            matching[byte] = value
    ascii_matching = tuple(matching.get(a) for a in ASCII)
    distances = tuple(_minimum(delete_min, diagonal_min, value)
                      for value in ascii_matching)
    old_distance = _minimum(delete_min, diagonal_min,
                            matching.get(source[position]))
    return {
        "schema": SCHEMA, "source": source, "target": target,
        "position": position, "source_length": len(source),
        "target_length": len(target), "prefix_distances": prefix,
        "suffix_distances": suffix, "deletion_costs": deletion_costs,
        "diagonal_costs": diagonal_costs, "A": delete_min,
        "B": diagonal_min, "ascii_order": ASCII, "B_ascii": ascii_matching,
        "distances": distances, "incumbent_distance": old_distance,
        "work": {"prefix_dp_cells": prefix_cells,
                 "suffix_dp_cells": suffix_cells,
                 "dp_cells": prefix_cells + suffix_cells,
                 "deletion_terms": len(deletion_costs),
                 "diagonal_terms": len(diagonal_costs),
                 "ascii_queries": len(distances), "incumbent_queries": 1},
        "exact_integer_result": True,
        "unicode_character_distance_claimed": False,
    }
