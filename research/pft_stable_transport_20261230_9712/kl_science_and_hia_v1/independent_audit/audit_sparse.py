"""Exact sparse-logit quantities; no exponentials and no softmax approximation."""
from audit_common import ROWS, V, identity, outside, require, same
from f32_exact import SCALE, words, units, qrecord


def selected_bytes(raw):
    require(len(raw) == 4*V, "selected_full_native_row")
    return b"".join(raw[4*j:4*j+4] for j in ROWS)


def retention(before_three, after, before_argmax, after_argmax):
    require(len(before_three) == 12 and len(after) == 4*V, "sparse_retention_shape")
    old, new = words(before_three),words(after)
    delta = [units(new[j])-units(old[i]) for i,j in enumerate(ROWS)]
    maximum = max(abs(x) for x in delta)
    oscillation = max([0]+delta)-min([0]+delta)
    unchanged = after_argmax == before_argmax
    return {"edited_differences_exact":[qrecord(x) for x in delta],
            "changed_edited_logit_bit_patterns":sum(old[i] != new[j] for i,j in enumerate(ROWS)),
            "max_abs_difference_exact":qrecord(maximum),
            "max_difference_at_most_1_over_5000":maximum*5000 <= SCALE,
            "argmax_unchanged":unchanged,"after_argmax":after_argmax,
            "parent_to_candidate_kl_upper_exact":qrecord(oscillation*oscillation,8*SCALE*SCALE),
            "kl_upper_scope":"pointwise finite native logits after full unedited-coordinate equality gate",
            "passed":maximum*5000 <= SCALE and unchanged}


def exact_three_row_bounds(before_three, after, trace):
    """Requires the caller to prove every outside logit unchanged first."""
    trace["exact_three_row_bound_calls"] += 1
    left,right = words(before_three),words(after)
    require(len(left) == 3 and len(right) == V, "three_row_bound_shape")
    d = [units(right[j])-units(left[i]) for i,j in enumerate(ROWS)]
    sq, total = sum(x*x for x in d),sum(d)
    osc = max([0]+d)-min([0]+d)
    require(4*sq-total*total >= 0 and 2*osc*osc <= 4*sq-total*total <= 4*sq,
            "exact_centered_quadratic_order")
    result = {"delta_exact":[qrecord(x) for x in d],
            "oscillation_kl_upper_exact":qrecord(osc*osc,8*SCALE*SCALE),
            "centered_Q_kl_upper_exact":qrecord(4*sq-total*total,16*SCALE*SCALE),
            "uncentered_kl_upper_exact":qrecord(sq,4*SCALE*SCALE),
            "direction":"parent_softmax_to_candidate_softmax",
            "scope":"one saved finite F32 logit pair; outside byte equality required; no empirical or population assertion"}
    trace["exact_three_row_bound_returns"] = trace.get("exact_three_row_bound_returns",0)+1
    return result


def cached_gate(meta, hidden, logits, cached_hidden, trace):
    require(bytes(hidden) == bytes(cached_hidden)
            and identity(hidden)["sha256"] == meta["hidden_sha256"], "old_cached_hidden_raw_and_sha")
    trace["cached_outside_sha_checks"] += 1
    digest = identity(outside(logits))["sha256"]
    require(digest == meta["outside_sha256"], "old_cached_outside_full_raw_sha")
    return digest


def compare_fields(observed, expected, code):
    require(type(observed) is dict and all(k in observed for k in expected)
            and same({k:observed[k] for k in expected},expected), code)


def approximate_scope(record):
    require(type(record) is dict and record.get("is_scientific_acceptance_gate") is False,
            "approximate_kl_not_gate")
    if record.get("available") is True:
        require(record.get("real_softmax_error_enclosure") is None, "approximate_kl_no_error_enclosure")
    return {"producer_record":record,"independently_recomputed":False,
            "used_for_any_audit_acceptance":False,
            "scope":"reported F64 measurement only; exact pointwise upper bounds are reported separately"}
