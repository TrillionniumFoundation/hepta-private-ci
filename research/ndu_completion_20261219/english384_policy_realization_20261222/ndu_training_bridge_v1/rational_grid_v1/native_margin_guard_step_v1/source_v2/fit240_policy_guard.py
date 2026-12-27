"""A fixed half-slack cap for all original public native action comparisons."""
from fit240_exact import Q, wire

ROWS = 240
PAIRS = 400
DIMENSION = 801


def policy_margin_guard(rows, calculation, coefficients, R, out):
    """Return a fresh coefficient map or a documented unchanged-incumbent no-op."""
    out.update(
        schema="hepta.FIT240.policy-margin-guard.v1", complete=False,
        rows_attempted=0, rows_completed=0, pair_attempts=0, pair_returns=0,
        derivative_coordinate_returns=0, pending_pair=None, pairs=[],
        decreasing_pairs=0, flat_pairs=0, increasing_pairs=0,
        initial_margin_failures=0, current_row=None,
        geometry_cap=wire(coefficients["cap"]),
        rule="min geometry cap and half robust slack over positive directional derivatives",
        target3_unique_max_is_sufficient_not_necessary=True,
        all_public_rows_required=True, observed_rounding_errors_used=False,
        additional_gradient_evaluations=0, additional_candidates=0)
    R.need(len(rows) == ROWS and len(calculation["affine"]) == ROWS,
           "policy_guard_fixed_rows")
    numerators = calculation["gradient_numerators"]
    gradient_denominator = calculation["gradient_denominator"]
    R.need(len(numerators) == 4
           and all(len(column) == DIMENSION for column in numerators)
           and type(gradient_denominator) is int and gradient_denominator > 0,
           "policy_guard_complete_gradient")
    q_squared = R.mul(Q, Q)
    derivative_denominator = R.mul(gradient_denominator, Q)
    out.update(affine_and_threshold_denominator=str(q_squared),
               directional_derivative_denominator=str(derivative_denominator),
               original_gradient_denominator=str(gradient_denominator),
               parameter_pair_error="||phi||_1/Q",
               reader_pair_error="3/Q")
    best = coefficients["cap"]
    limiting = {"kind": "geometry"}
    minimum_slack = None

    for row, affine in zip(rows, calculation["affine"]):
        R.tick()
        out["rows_attempted"] += 1
        out["current_row"] = row["index"]
        x = row["x"] + [Q]
        R.need(len(x) == DIMENSION and len(affine) == 4,
               "policy_guard_public_feature_shape")
        feature_l1 = 0
        for value in x:
            feature_l1 = R.add(feature_l1, abs(value))
        threshold = R.add(R.mul(3, Q), feature_l1)
        target = row["target"]
        for competitor in range(4):
            if not row["legal"][competitor] or competitor == target:
                continue
            out["pair_attempts"] += 1
            pending = {
                "row_index": row["index"], "public_key_sha256": row["key_sha256"],
                "target": target, "competitor": competitor,
                "feature_l1_q24_augmented": str(feature_l1),
                "threshold_numerator": str(threshold), "coordinate_returns": 0,
                "complete": False}
            out["pending_pair"] = pending
            margin = R.sub(affine[target], affine[competitor])
            slack = R.sub(margin, threshold)
            pending.update(margin_numerator=str(margin), slack_numerator=str(slack))
            derivative = 0
            try:
                for j, value in enumerate(x):
                    difference = R.sub(numerators[target][j], numerators[competitor][j])
                    derivative = R.add(derivative, R.mul(difference, value))
                    pending["coordinate_returns"] += 1
                    out["derivative_coordinate_returns"] += 1
            finally:
                pending["directional_derivative_numerator"] = str(derivative)
            half_cap = None
            if derivative > 0 and slack > 0:
                half_cap = (R.mul(slack, gradient_denominator),
                            R.mul(R.mul(2, Q), derivative))
                pending["half_slack_cap_unreduced"] = {
                    "numerator": str(half_cap[0]), "denominator": str(half_cap[1])}
            else:
                pending["half_slack_cap_unreduced"] = None
            pending["complete"] = True
            out["pairs"].append(pending)
            out["pair_returns"] += 1
            out["pending_pair"] = None
            if minimum_slack is None or R.compare(slack, minimum_slack) < 0:
                minimum_slack = slack
            if slack <= 0:
                out["initial_margin_failures"] += 1
            if derivative > 0:
                out["decreasing_pairs"] += 1
            elif derivative < 0:
                out["increasing_pairs"] += 1
            else:
                out["flat_pairs"] += 1
            if half_cap is not None and R.cmp(half_cap, best) < 0:
                best = half_cap
                limiting = {"kind": "public_pair", "row_index": row["index"],
                            "public_key_sha256": row["key_sha256"],
                            "target": target, "competitor": competitor}
        out["rows_completed"] += 1

    R.need(out["rows_completed"] == ROWS and out["pair_returns"] == PAIRS
           and out["derivative_coordinate_returns"] == PAIRS * DIMENSION,
           "policy_guard_complete_fixed_comparisons")
    out["minimum_initial_robust_slack"] = wire(R.rational(minimum_slack, q_squared))
    if out["initial_margin_failures"]:
        out.update(complete=True, selected="no_op",
                   stop_reason="original_native_point_lacks_uniform_pair_rounding_margin",
                   policy_cap=wire((0, 1)), retained_incumbent_required=True,
                   no_learning_impossibility_claimed=True)
        return None

    exact_cap = R.rational(best[0], best[1])
    cap = R.directed32(exact_cap, False)
    out.update(cap_before_external_rounding=wire(exact_cap),
               policy_cap=wire(cap), limiting=limiting,
               external_fraction_bits=32)
    R.need(cap[0] >= 0 and R.cmp(cap, coefficients["cap"]) <= 0,
           "policy_cap_does_not_enlarge_geometry")
    if cap[0] == 0:
        out.update(complete=True, selected="no_op",
                   stop_reason="policy_cap_underflows_fixed_external_grid",
                   retained_incumbent_required=True,
                   no_learning_impossibility_claimed=True)
        return None

    remaining_denominator = R.mul(R.mul(q_squared, cap[1]), gradient_denominator)
    out["remaining_margin_denominator"] = str(remaining_denominator)
    out["strict_pair_checks"] = 0
    minimum_remaining = None
    for pair in out["pairs"]:
        slack = R.integer(int(pair["slack_numerator"]))
        derivative = R.integer(int(pair["directional_derivative_numerator"]))
        remaining = R.sub(
            R.mul(R.mul(slack, cap[1]), gradient_denominator),
            R.mul(R.mul(cap[0], derivative), Q))
        pair["remaining_margin_above_full_rounding_bound_numerator"] = str(remaining)
        R.need(remaining > 0, "strict_pair_after_future_parameter_and_reader_rounding")
        out["strict_pair_checks"] += 1
        if minimum_remaining is None or R.compare(remaining, minimum_remaining) < 0:
            minimum_remaining = remaining
    out["minimum_remaining_margin"] = wire(
        R.rational(minimum_remaining, remaining_denominator))
    guarded = dict(coefficients)
    guarded["cap"] = cap
    out.update(complete=True, selected="guarded_profile",
               coefficient_report_left_unchanged=True,
               expected_result="same native table, conditional same-law value; no strict NDU gain")
    return guarded
