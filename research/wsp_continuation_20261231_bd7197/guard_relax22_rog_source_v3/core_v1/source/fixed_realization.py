"""Fixed label-free F32 realization: 63 positive dyadic trials, then raw identity."""
from .rational import Q, N, need, digest
from . import exact_f32 as E
from . import payload_check as P

def prepare(problem, a):
    data = {"current": problem["data"]["current_raw"], "parent": problem["data"]["parent_raw"],
            "old48_words": problem["domain"]["original_old24_words"], "anchor": problem["a0"],
            "rows": tuple((r["name"], r["constant"], r["coefficients"]) for r in problem["rows"])}
    state = P.check_original(data, a)
    # No TRAIN labels, residuals, objective, or exposed data enter the realization context.
    return {"data": data, "state": state, "rows": problem["rows"], "anchor": problem["a0"]}

def round_half(value, a):
    a.mark("RNE_calls_attempted", cap=2268)
    original = E.nonnegative_f32_value
    def counted(word):
        a.due()
        a.mark("RNE_F32_decode_attempted", cap=79380)
        answer = original(word)
        a.check(answer)
        a.mark("RNE_F32_decode_completed")
        return answer
    E.nonnegative_f32_value = counted
    try:
        result = E.nearest_even_half_word(value)
    finally:
        E.nonnegative_f32_value = original
    need(type(result["binary_search_comparisons"]) is int
         and 0 < result["binary_search_comparisons"] <= 31, "BOUNDED_RNE_SEARCH")
    a.mark("RNE_binary_comparisons_returned", result["binary_search_comparisons"], cap=70308)
    a.mark("RNE_calls_returned")
    return result

def realize(context, target, a, emit, label):
    a.mark("F32_paths_attempted", cap=3)
    a.state(target)
    need(all(a.row(row, target, "F32_target") >= 0 for row in context["rows"]),
         "INDEPENDENTLY_QUALIFIED_TARGET_STILL_FEASIBLE")
    anchor = context["anchor"]
    for trial in range(64):
        a.due()
        a.mark("F32_trials_attempted", cap=192)
        tau = Q(1, 1 << trial) if trial < 63 else Q()
        emit("F32_TRIAL_INTENT", {"arm": label, "trial": trial + 1, "tau": tau,
                                  "explicit_original_byte_fallback": trial == 63})
        rounding = []
        if trial < 63:
            interpolated = tuple(a.add(x, a.mul(tau, a.sub(y, x))) for x, y in zip(anchor, target))
            selected = []
            point = []
            for value in interpolated:
                result = round_half(a.div(value, Q(2)), a)
                selected.append(result["word"])
                point.append(a.mul(Q(2), result["value"]))
                rounding.append(result)
            selected, point = tuple(selected), a.state(tuple(point))
        else:
            selected = context["state"]["half_words"]
            point = anchor
        slacks = tuple(a.row(row, point, "F32_trial") for row in context["rows"])
        failures = tuple(i for i, value in enumerate(slacks) if value < 0)
        emit("F32_TRIAL_RETURN", {"arm": label, "trial": trial + 1, "tau": tau,
              "selected_half_words": selected, "point": point, "rounding": rounding,
              "failed_row_indices": failures, "slacks_sha256": digest(slacks),
              "all_retained_pass": not failures})
        a.mark("F32_trials_completed")
        if failures:
            need(trial < 63, "ORIGINAL_BYTE_FALLBACK_FAILED")
            continue
        raw = P.materialize(context["data"]["current"], context["state"]["half_words"], selected)
        a.mark("F32_payload_materializations_completed", cap=3)
        physical = P.independent_payload(context["data"], context["state"], selected, raw, a)
        physical["schema"] = "hepta.guard-relax22.physical-check.v1"
        physical["rational_wire_format"] = "signed_hex_numerator_positive_hex_denominator"
        a.mark("F32_paths_returned")
        return {"raw": raw, "point": point, "physical": physical,
                "selected_trial": trial + 1, "tau": tau, "selected_half_words": selected,
                "identity_bytes": raw == context["data"]["current"],
                "quality_based_selection": False}
    raise AssertionError("UNREACHABLE_AFTER_EXPLICIT_FALLBACK")
