"""Exact source-only proposal; no IO, float conversion, model or solver dependency.

The caller must bind the original Fraction halfspaces and original model bytes.
No scientific execution, candidate materialization or production admission is
implied by importing this module. A continuous point is not a physical edit.
"""
from fractions import Fraction as Q

MAX_F32_WORD = 0x7f7fffff
MAX_HALFSPACES = 370

def need(ok, code):
    if not ok:
        raise ValueError(code)

def rows_checked(rows):
    need(type(rows) is tuple and 3 <= len(rows) <= MAX_HALFSPACES,
         "BOUNDED_ORIGINAL_HALFSPACES")
    by_name = {}
    for row in rows:
        need(type(row) is dict and set(row) == {"name", "constant", "alpha", "gamma"},
             "HALFSPACE_SCHEMA")
        name = row["name"]
        need(type(name) is str and 0 < len(name) <= 128 and name not in by_name,
             "UNIQUE_BOUNDED_ROW_NAME")
        need(all(type(row[k]) is Q for k in ("constant", "alpha", "gamma")),
             "EXACT_RATIONAL_COEFFICIENTS")
        by_name[name] = row
    expected = {
        "alpha_ge_zero": (Q(0), Q(1), Q(0)),
        "alpha_le_one": (Q(1), Q(-1), Q(0)),
        "gamma_ge_zero": (Q(0), Q(0), Q(1)),
    }
    for name, coefficients in expected.items():
        need(name in by_name and tuple(by_name[name][k] for k in
             ("constant", "alpha", "gamma")) == coefficients, "EXPLICIT_FIXED_DOMAIN")
    return by_name

def combine_weights(left, left_scale, right, right_scale):
    need(left_scale > 0 and right_scale > 0, "POSITIVE_ELIMINATION_MULTIPLIERS")
    out = {}
    for weights, scale in ((left, left_scale), (right, right_scale)):
        for name, weight in weights.items():
            out[name] = out.get(name, Q(0)) + scale * weight
    return out

def verify_infeasibility(rows, weights):
    by_name = rows_checked(rows)
    need(type(weights) is dict and 0 < len(weights) <= 4,
         "BOUNDED_INFEASIBILITY_SUPPORT")
    need(all(type(name) is str and name in by_name and
             type(weight) is Q and weight > 0
             for name, weight in weights.items()), "NONNEGATIVE_ORIGINAL_COMBINATION")
    totals = {key: sum((weight * by_name[name][key]
                       for name, weight in weights.items()), Q(0))
              for key in ("constant", "alpha", "gamma")}
    need(totals["alpha"] == 0 and totals["gamma"] == 0 and
         totals["constant"] < 0, "EXACT_NEGATIVE_CONSTANT")
    return {"verified": True, "totals": totals, "support": len(weights)}

def project_lexicographic(rows):
    """Minimize alpha, then gamma, over the continuous original halfspaces.

    Returns a unique rational point or a directly checkable nonnegative
    combination of at most four original rows. This is not a financial objective.
    No F32 realization is performed here.
    """
    by_name = rows_checked(rows)
    lower = [r for r in rows if r["gamma"] > 0]
    upper = [r for r in rows if r["gamma"] < 0]
    direct = [r for r in rows if r["gamma"] == 0]
    need(lower and upper, "FINITE_GAMMA_LOWER_AND_UPPER_REQUIRED")
    projected = []
    for row in direct:
        projected.append((row["constant"], row["alpha"], {row["name"]: Q(1)}))
    for low in lower:
        for high in upper:
            ql, qu = low["gamma"], high["gamma"]
            projected.append((ql * high["constant"] - qu * low["constant"],
                              ql * high["alpha"] - qu * low["alpha"],
                              {low["name"]: -qu, high["name"]: ql}))
    counts = {"original_rows": len(rows), "direct_rows": len(direct),
              "lower_gamma_rows": len(lower), "upper_gamma_rows": len(upper),
              "projected_rows_constructed": len(projected),
              "pair_rows_constructed": len(lower) * len(upper)}
    lower_bound = upper_bound = None
    lower_row = upper_row = None
    for c, p, weights in projected:
        if p == 0:
            if c < 0:
                verified = verify_infeasibility(rows, weights)
                return {"status": "CONTINUOUS_INFEASIBLE", "weights": weights,
                        "verification": verified, "counts": counts,
                        "physical_words_examined": 0}
        elif p > 0:
            bound = -c / p
            if lower_bound is None or bound > lower_bound:
                lower_bound, lower_row = bound, (c, p, weights)
        else:
            bound = -c / p
            if upper_bound is None or bound < upper_bound:
                upper_bound, upper_row = bound, (c, p, weights)
    need(lower_bound is not None and upper_bound is not None,
         "EXPLICIT_ALPHA_DOMAIN_MUST_BOUND")
    if lower_bound > upper_bound:
        weights = combine_weights(lower_row[2], -upper_row[1],
                                  upper_row[2], lower_row[1])
        verified = verify_infeasibility(rows, weights)
        return {"status": "CONTINUOUS_INFEASIBLE", "weights": weights,
                "verification": verified, "counts": counts,
                "physical_words_examined": 0}
    alpha = lower_bound
    gamma = max(-(row["constant"] + row["alpha"] * alpha) / row["gamma"]
                for row in lower)
    excess = tuple((row["name"], row["constant"] + row["alpha"] * alpha
                    + row["gamma"] * gamma) for row in rows)
    need(all(value >= 0 for _, value in excess), "ORIGINAL_HALFSPACE_RECHECK")
    return {"status": "CONTINUOUS_LEXICOGRAPHIC_POINT",
            "alpha_interval": (lower_bound, upper_bound), "alpha": alpha,
            "gamma": gamma, "original_excesses": excess, "counts": counts,
            "physical_words_examined": 0, "physical_feasibility_claimed": False,
            "NDU_optimized": False}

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

def propose_primary_words(alpha, gamma, centered_coefficients):
    need(type(alpha) is Q and type(gamma) is Q and 0 <= alpha <= 1 and gamma >= 0,
         "FIXED_PARAMETER_DOMAIN")
    need(type(centered_coefficients) is tuple and len(centered_coefficients) == 12 and
         all(type(x) is Q for x in centered_coefficients) and
         sum(centered_coefficients, Q(0)) == 0, "TWELVE_CENTERED_EXACT_COEFFICIENTS")
    ideal = tuple(gamma + alpha * x for x in centered_coefficients)
    need(all(x >= 0 for x in ideal), "NONNEGATIVE_PRIMARY")
    if alpha == 0:
        one = nearest_even_half_word(gamma / 2)
        records = (one,) * 12
        round_calls = 1
        search_comparisons = one["binary_search_comparisons"]
    else:
        records = tuple(nearest_even_half_word(x / 2) for x in ideal)
        round_calls = 12
        search_comparisons = sum(r["binary_search_comparisons"] for r in records)
    words = tuple(r["word"] for r in records)
    realized = tuple(2 * r["value"] for r in records)
    return {"schema": "hepta.posterior-affine.physical-word-proposal.v1",
            "alpha": alpha, "gamma": gamma, "ideal_coefficients": ideal,
            "half_words": words, "effective_coefficients": realized,
            "coefficient_errors": tuple(y - x for x, y in zip(ideal, realized)),
            "nearest_even_calls": round_calls,
            "binary_search_comparisons": search_comparisons,
            "payload_materialized": False, "guard_rechecked": False,
            "actual_consumer_checked": False, "accepted": False,
            "realized_affine_membership_not_assumed": True}

def posterior_word_patch(half_words):
    """Return 48 payload-relative byte offsets and words; no writes or container IO."""
    need(type(half_words) is tuple and len(half_words) == 12 and
         all(type(x) is int and 0 <= x <= MAX_F32_WORD for x in half_words),
         "TWELVE_NONNEGATIVE_FINITE_WORDS")
    edits = []
    for h, word in enumerate(half_words):
        j = 24 + 2 * h
        for row, column, signed_word in (
            (0, j, word ^ 0x80000000), (0, j + 1, word),
            (1, j, word), (1, j + 1, word ^ 0x80000000)):
            edits.append((4 * (48 * row + column), signed_word))
    return tuple(sorted(edits))
