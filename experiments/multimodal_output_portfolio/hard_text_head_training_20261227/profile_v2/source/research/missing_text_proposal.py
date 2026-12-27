"""Source-only bounded hard-text proposal primitives, never a generator gate.

Only already released training targets may be supplied to alignment.  The
inference generator receives the completed new owner and visible packet,
never these targets or the DP table.  No solver, model or codec is imported.
"""
from fractions import Fraction as F
import math

ASCII = tuple(range(33, 127))


def _mask(raw):
    if type(raw) is not bytes or len(raw) > 63:
        raise ValueError("Canonical bounded observed text bytes")
    offset, missing = 0, []
    for j, c in enumerate(raw.decode("utf-8", "strict")):
        if j % 2 and not c.isspace():
            if c != "_":
                raise ValueError("Original odd nonspace underscore corruption")
            missing.append(offset)
        offset += len(c.encode("utf-8"))
    return tuple(missing)


def aligned_text_proposal(observed, missing, incumbent, target, *, retain):
    """Minimize byte Levenshtein over the full legal fixed-length text class.

    This is a supervised discrete proposal, not a gradient.  Every completed
    DP row and traceback is returned to the retainer before later assertions.
    """
    if not callable(retain):
        raise TypeError("Explicit complete request/return retainer")
    retain({"operation": "alignment", "phase": "request", "observed": observed,
            "missing": missing, "incumbent": incumbent, "target": target})
    if (type(missing) is not tuple or missing != _mask(observed)
            or type(incumbent) is not bytes or len(incumbent) != len(observed)
            or type(target) is not bytes or len(target) > 63):
        raise ValueError("Bounded original mask/length and released training target")
    incumbent.decode("utf-8", "strict"); target.decode("utf-8", "strict")
    hidden = set(missing)
    if any((v not in ASCII if j in hidden else v != observed[j]) for j, v in enumerate(incumbent)):
        raise ValueError("Incumbent is an element of the same legal output class")
    n, m = len(observed), len(target)
    table = [list(range(m + 1))]
    parents = [["I"] * (m + 1)]
    letters = [[None] * (m + 1)]
    retain({"operation": "DP_row", "phase": "returned", "row": 0,
            "cost": tuple(table[0]), "parent": tuple(parents[0]), "letter": tuple(letters[0])})
    for j in range(1, n + 1):
        cost, parent, letter = [j], ["D"], [incumbent[j - 1]]
        for k in range(1, m + 1):
            target_letter = target[k - 1]
            match = (target_letter in ASCII if j - 1 in hidden else target_letter == observed[j - 1])
            chosen = target_letter if match else incumbent[j - 1]
            candidates = ((table[j - 1][k - 1] + (not match), 0, "G", chosen),
                          (table[j - 1][k] + 1, 1, "D", incumbent[j - 1]),
                          (cost[k - 1] + 1, 2, "I", None))
            value, _, edge, char = min(candidates)
            cost.append(int(value)); parent.append(edge); letter.append(char)
        table.append(cost); parents.append(parent); letters.append(letter)
        retain({"operation": "DP_row", "phase": "returned", "row": j,
                "cost": tuple(cost), "parent": tuple(parent), "letter": tuple(letter)})
    chosen = list(incumbent); trace = []; j, k = n, m
    while j or k:
        edge = parents[j][k]
        trace.append((j, k, edge, letters[j][k]))
        if edge == "G":
            chosen[j - 1] = letters[j][k]; j -= 1; k -= 1
        elif edge == "D":
            chosen[j - 1] = letters[j][k]; j -= 1
        else:
            k -= 1
    payload_proposal = bytes(chosen)
    result = {"proposed_text_bytes": payload_proposal, "minimum_byte_edit_distance": table[n][m],
        "quality_upper_in_legal_class": F(1) - F(table[n][m], max(1, n, m)),
        "traceback": tuple(trace), "table": tuple(tuple(row) for row in table),
        "input_byte_length": n, "target_byte_length": m,
        "DP_cells": n * m, "candidate_transitions": 3 * n * m,
        "head_representability_claimed": False, "actual_codec_emission": False}
    retain({"operation": "alignment", "phase": "returned", "value": result})
    payload_proposal.decode("utf-8", "strict")
    if any(chosen[i] != observed[i] for i in range(n) if i not in hidden):
        raise AssertionError("Visible bytes remain original")
    if any(chosen[i] not in ASCII for i in missing):
        raise AssertionError("Only legal missing ASCII bytes")
    return result


def separator_problem(features, contexts):
    """One LP proposal: 17 bounded coefficients plus margin, at most 44 rows.

    Matrix is for a minimization solver, x=(v[0:17], gamma).  This function
    neither calls a solver nor claims its result is feasible or optimal.
    """
    if (type(features) is not tuple or len(features) not in (2, 44)
            or type(contexts) is not tuple or len(contexts) != len(features)
            or any(type(c) is not int or c not in (0, 1) for c in contexts)
            or contexts.count(0) != len(features) // 2):
        raise ValueError("Two fixed contexts, either two roots or 44 full endpoint rows")
    rows = []
    for x, context in zip(features, contexts):
        if (type(x) is not tuple or len(x) != 16
                or any(type(a) is not float or not math.isfinite(a) or abs(a) > 1 + 2**-24 for a in x)):
            raise ValueError("Original complete F64 learned readout row")
        sign = 1.0 if context == 0 else -1.0
        rows.append(tuple(-sign * a for a in (*x, 1.0)) + (1.0,))
    return {"objective": (0.0,) * 17 + (-1.0,), "A_ub": tuple(rows), "b_ub": (0.0,) * len(rows),
        "bounds": ((-4.0, 4.0),) * 17 + ((0.0, 69.0),),
        "variables": 18, "inequalities": len(rows), "solver_calls_per_candidate_cap": 1,
        "solver_retry_allowed": False, "solver_result_is_only_proposal": True}


def exact_separator_certificate(features, contexts, v):
    if (type(v) is not tuple or len(v) != 17
            or any(type(a) is not float or not math.isfinite(a) or abs(a) > 4 for a in v)):
        raise ValueError("Returned stored-F64 separator in the original head box")
    separator_problem(features, contexts)
    vf = tuple(F.from_float(a) for a in v)
    margins = tuple((1 if c == 0 else -1) * sum((F.from_float(xj) * wj
        for xj, wj in zip((*x, 1.0), vf)), F()) for x, c in zip(features, contexts))
    return {"stored_word_real_margins": margins, "minimum_margin": min(margins),
        "strictly_separates_stored_features": min(margins) > 0,
        "actual_BLAS_or_F32_margin_certified": False, "heldout_or_population_claimed": False}


def text_head_patch(masks, texts, separator):
    """Return full 94-class rows at the union of input-defined missing slots.

    Decoder still uses its original argmax.  Rows outside this patch must be
    copied byte-for-byte by a new, separately admitted owner builder.
    """
    if (type(masks) is not tuple or len(masks) != 2 or type(texts) is not tuple or len(texts) != 2
            or any(type(m) is not tuple for m in masks) or any(type(t) is not bytes or len(t) > 63 for t in texts)):
        raise ValueError("Two explicit input masks and complete proposed training texts")
    if (type(separator) is not tuple or len(separator) != 17
            or any(type(x) is not float or not math.isfinite(x) or abs(x) > 4 for x in separator)):
        raise ValueError("Bounded F64 separator words")
    for mask, text in zip(masks, texts):
        if (len(set(mask)) != len(mask) or any(type(j) is not int or not 0 <= j < len(text)
                or text[j] not in ASCII for j in mask)):
            raise ValueError("Legal fixed missing positions and ASCII proposal bytes")
    rows = []
    for j in sorted(set(masks[0]) | set(masks[1])):
        needed = [(i, texts[i][j]) for i in (0, 1) if j in masks[i]]
        by_class = {c: (0.0,) * 17 for c in ASCII}
        if len(needed) == 1 or needed[0][1] == needed[-1][1]:
            by_class[needed[0][1]] = (0.0,) * 16 + (4.0,)
        else:
            by_class[needed[0][1]] = separator
            by_class[needed[1][1]] = tuple(-x for x in separator)
        rows.extend({"flat_text_output_index": 257 * j + c,
            "weights": by_class[c][:16], "bias": by_class[c][16]} for c in ASCII)
    return {"rows": tuple(rows), "changed_slots_upper_bound": len(rows) * 17,
        "non_ASCII_and_non_text_rows_must_be_unchanged": True,
        "actual_head_or_payload_returned": False, "new_owner_admitted": False}
