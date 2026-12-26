"""Unexecuted content/state specification; no dispatch, solver or authority.

The future owned runtime must authenticate the immutable problem, old state and
actual output before calling this logic.  These definitions do not implement
that runtime.  A diagnostic hash or synthetic transition is not an owned record.
"""

from bounds_spec import (analytic_high, compare_words, direction_from_scaled,
                         feasible_gap, lambda_word, magnitude_scaled, need,
                         nonnegative, positive_word, M_SCALED)

SCHEMA = "hepta.lsq159.controller-state-spec.v1"
STATE_FIELDS = {
    "schema", "problem_id", "radius_word", "work_radius_word", "epsilon_word",
    "phase", "expected_lambda_word", "high_proof", "lo_word", "hi_word",
    "midpoints_planned", "logical_solves_planned", "completed_observations",
    "best", "termination_reason", "decision", "adoption_authority",
    "source_authentication_performed",
}


def digest_shape(value):
    need(type(value) is str and len(value) == 64
         and all(c in "0123456789abcdef" for c in value), "IDENTITY_FORMAT")


def validate_state(state):
    need(type(state) is dict and set(state) == STATE_FIELDS, "STATE_FIELDS")
    need(state["schema"] == SCHEMA, "STATE_SCHEMA")
    digest_shape(state["problem_id"])
    positive_word(state["radius_word"])
    positive_word(state["work_radius_word"])
    need(compare_words(state["work_radius_word"], state["radius_word"]) <= 0,
         "WORK_RADIUS_CONTRACT")
    if state["epsilon_word"] is not None:
        lambda_word(state["epsilon_word"])
    need(state["decision"] is None and state["adoption_authority"] is None
         and state["source_authentication_performed"] is False, "NO_AUTHORITY")
    for key, cap in (("midpoints_planned", 63), ("logical_solves_planned", 65),
                     ("completed_observations", 65)):
        need(type(state[key]) is int and 0 <= state[key] <= cap, "COUNT_DOMAIN")
    need(state["completed_observations"] <= state["logical_solves_planned"],
         "OBSERVATION_COUNT")
    high = state["high_proof"]
    need(type(high) is dict and set(high) == {"kind", "high_word", "exponent"},
         "HIGH_PROOF_FIELDS")
    if high["kind"] == "ZERO_RHS":
        need(high["high_word"] is None and high["exponent"] is None, "ZERO_HIGH")
    elif high["kind"] == "ANALYTIC_TRUE_INSIDE":
        need(type(high["exponent"]) is int and 0 <= high["exponent"] <= 1023
             and high["high_word"] == (high["exponent"] + 1023) << 52,
             "ANALYTIC_HIGH_CONTENT")
    else:
        need(high["kind"] == "FINITE_HIGH_NOT_CERTIFIED"
             and type(high["exponent"]) is int and 1023 < high["exponent"] <= 2102
             and high["high_word"] is None, "UNAVAILABLE_HIGH_CONTENT")
    best = state["best"]
    if best is not None:
        need(type(best) is dict and set(best) == {
            "output_identity", "lambda_word", "gap_numerator", "denominator_scaled",
            "actual_squared_scaled", "ordinal"}, "BEST_FIELDS")
        digest_shape(best["output_identity"])
        lambda_word(best["lambda_word"])
        nonnegative(best["gap_numerator"], 8448, "BEST_GAP_CAP")
        nonnegative(best["actual_squared_scaled"], 4204, "BEST_NORM_CAP")
        need(type(best["denominator_scaled"]) is int
             and best["denominator_scaled"] == M_SCALED + magnitude_scaled(best["lambda_word"])
             and best["actual_squared_scaled"] <= magnitude_scaled(state["radius_word"]) ** 2
             and type(best["ordinal"]) is int
             and 1 <= best["ordinal"] <= state["completed_observations"], "BEST_CONTENT")
    phase = state["phase"]
    need(phase in ("EXPECT_ZERO", "EXPECT_HIGH", "EXPECT_MID", "STOPPED"), "PHASE")
    if phase == "STOPPED":
        need(state["expected_lambda_word"] is None
             and type(state["termination_reason"]) is str, "STOPPED_SHAPE")
        return
    need(state["termination_reason"] is None, "RUNNING_TERMINATION")
    pending = lambda_word(state["expected_lambda_word"])
    if phase == "EXPECT_ZERO":
        need(pending == 0 and state["lo_word"] is None and state["hi_word"] is None
             and state["midpoints_planned"] == 0
             and state["logical_solves_planned"] == 1, "ZERO_STATE")
    elif phase == "EXPECT_HIGH":
        need(state["lo_word"] == 0 and state["hi_word"] is None
             and pending == state["high_proof"]["high_word"]
             and state["midpoints_planned"] == 0
             and state["logical_solves_planned"] == 2, "HIGH_STATE")
    else:
        lo, hi = lambda_word(state["lo_word"]), lambda_word(state["hi_word"])
        need(lo < pending < hi and pending == lo + ((hi - lo) >> 1)
             and 1 <= state["midpoints_planned"] <= 63
             and state["logical_solves_planned"] == 2 + state["midpoints_planned"],
             "MIDPOINT_STATE")


def initial_plan(problem_id, b_words, radius_word, work_radius_word,
                 epsilon_word=None):
    """Mathematical precondition: the separately bound original G-mI proof passed.

    Source admission and ownership are NOT performed here.  No input packet or
    parameter vector is published.  A ZERO_RHS result specifies a new controller
    identity branch, not an invocation of the old LDL kernel.
    """
    digest_shape(problem_id)
    positive_word(radius_word)
    positive_word(work_radius_word)
    need(compare_words(work_radius_word, radius_word) <= 0, "WORK_RADIUS_CONTRACT")
    if epsilon_word is not None:
        lambda_word(epsilon_word)
    high = analytic_high(b_words, work_radius_word)
    zero = high["kind"] == "ZERO_RHS"
    state = {"schema": SCHEMA, "problem_id": problem_id,
             "radius_word": radius_word, "work_radius_word": work_radius_word,
             "epsilon_word": epsilon_word,
             "phase": "STOPPED" if zero else "EXPECT_ZERO",
             "expected_lambda_word": None if zero else 0,
             "high_proof": high, "lo_word": None, "hi_word": None,
             "midpoints_planned": 0, "logical_solves_planned": 0 if zero else 1,
             "completed_observations": 0, "best": None,
             "termination_reason": "EXACT_ZERO_RHS_IDENTITY" if zero else None,
             "decision": None, "adoption_authority": None,
             "source_authentication_performed": False}
    validate_state(state)
    return state


def stopped(state, reason):
    result = dict(state)
    result.update(phase="STOPPED", expected_lambda_word=None,
                  termination_reason=reason)
    validate_state(result)
    return result


def verify_bound_content(state, summary):
    """Recheck arithmetic relations, not the authenticity of S/Q or the matrix."""
    need(type(summary) is dict
         and summary.get("schema") == "hepta.lsq159.controller-bounds-spec.v1",
         "SUMMARY_SCHEMA")
    lambda_word(summary.get("lambda_word"))
    for name in ("radius_word", "work_radius_word", "epsilon_word"):
        need(summary.get(name) == state[name], "SUMMARY_CONSTRAINT_IDENTITY")
    need(summary.get("lambda_word") == state["expected_lambda_word"]
         and summary.get("matrix_lower_bound") == "1/131072"
         and summary.get("decision") is None
         and summary.get("adoption_authority") is None, "SUMMARY_DOMAIN")
    s, q = summary["actual_squared_scaled"], summary["residual_upper_squared_scaled"]
    work = magnitude_scaled(state["work_radius_word"])
    exact_direction = direction_from_scaled(s, q, work * work,
                                            state["expected_lambda_word"])
    radius = magnitude_scaled(state["radius_word"])
    exact_gap = feasible_gap(s, q, radius * radius,
                            state["expected_lambda_word"], state["epsilon_word"])
    for key, value in {**exact_direction, **exact_gap}.items():
        need(summary.get(key) == value, "SUMMARY_ARITHMETIC_RELATION")
    need(exact_direction["classification"] != "INSIDE" or exact_gap["actual_ball"],
         "INSIDE_IMPLIES_ACTUAL_BALL")


def offer_feasible(state, summary, output_identity):
    if not summary["actual_ball"]:
        return state
    proposal = {"output_identity": output_identity,
                "lambda_word": state["expected_lambda_word"],
                "gap_numerator": summary["gap_numerator"],
                "denominator_scaled": summary["denominator_scaled"],
                "actual_squared_scaled": summary["actual_squared_scaled"],
                "ordinal": state["completed_observations"]}
    best = state["best"]
    # The common factor 2**3222 cancels.  A tie retains the earlier observation.
    if best is None or (proposal["gap_numerator"] * best["denominator_scaled"]
                        < best["gap_numerator"] * proposal["denominator_scaled"]):
        result = dict(state)
        result["best"] = proposal
        return result
    return state


def schedule_midpoint(state):
    lo, hi = lambda_word(state["lo_word"]), lambda_word(state["hi_word"])
    need(lo < hi, "BRACKET_ORDER")
    if hi - lo <= 1:
        return stopped(state, "INDETERMINATE_ADJACENT_WORDS")
    if state["midpoints_planned"] >= 63:
        return stopped(state, "INDETERMINATE_MIDPOINT_CAP")
    result = dict(state)
    result.update(phase="EXPECT_MID", expected_lambda_word=lo + ((hi - lo) >> 1),
                  midpoints_planned=state["midpoints_planned"] + 1,
                  logical_solves_planned=state["logical_solves_planned"] + 1)
    validate_state(result)
    return result


def observe(state, actual_lambda_word, completion, numeric_status,
            summary=None, output_identity=None):
    """Consume ONE logical completed point, never execute or retry a call.

    A source-bound owned bridge must validate raw intent/done, actual buffers,
    immutable problem and state sequence.  Unknown termination changes no bound
    and cannot generate another solve.  Recorded prefix counts are not inferred
    from the planned-solve counter in this mathematical state.
    """
    validate_state(state)
    need(state["phase"] != "STOPPED", "TERMINAL_STATE_HAS_NO_NEXT_CALL")
    need(lambda_word(actual_lambda_word) == state["expected_lambda_word"],
         "PENDING_LAMBDA_IDENTITY")
    need(completion in ("RETURNED", "FAULTED", "TERMINATION_UNKNOWN"),
         "COMPLETION_SCHEMA")
    if completion != "RETURNED":
        return stopped(state, "EXECUTION_" + completion)
    need(type(numeric_status) is int and 0 <= numeric_status <= 7,
         "LDL_STATUS_SCHEMA")
    current = dict(state)
    current["completed_observations"] += 1
    if numeric_status != 0:
        return stopped(current, "COMPLETED_LDL_REFUSAL")
    digest_shape(output_identity)
    if summary is None:
        return stopped(current, "INDETERMINATE_BOUNDS_UNAVAILABLE")
    verify_bound_content(current, summary)
    current = offer_feasible(current, summary, output_identity)
    if summary["actual_ball"] and summary["epsilon_pass"] is True:
        return stopped(current, "PREDECLARED_EPSILON_CERTIFIED")
    direction = summary["classification"]
    if direction == "STRADDLE":
        return stopped(current, "INDETERMINATE_STRADDLE")
    if current["phase"] == "EXPECT_ZERO":
        if direction == "INSIDE":
            return stopped(current, "UNCONSTRAINED_FEASIBLE_BOUND_ONLY"
                           if current["epsilon_word"] is None
                           else "INDETERMINATE_UNCONSTRAINED_ACCURACY")
        if current["high_proof"]["kind"] != "ANALYTIC_TRUE_INSIDE":
            return stopped(current, "INDETERMINATE_NO_FINITE_HIGH")
        current.update(phase="EXPECT_HIGH", lo_word=0,
                       expected_lambda_word=current["high_proof"]["high_word"],
                       logical_solves_planned=2)
        validate_state(current)
        return current
    if current["phase"] == "EXPECT_HIGH":
        if direction != "INSIDE":
            return stopped(current, "INCONSISTENT_ANALYTIC_HIGH_EVIDENCE")
        current["hi_word"] = actual_lambda_word
        return schedule_midpoint(current)
    old_width = current["hi_word"] - current["lo_word"]
    current["lo_word" if direction == "OUTSIDE" else "hi_word"] = actual_lambda_word
    new_width = current["hi_word"] - current["lo_word"]
    need(new_width <= (old_width + 1) // 2, "INTEGER_WIDTH_INVARIANT")
    return schedule_midpoint(current)
