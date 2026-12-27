"""One fixed two-row, four-cell finite-horizon numerical experiment.

This is NEW numerical work when root executes it. The author only compiles
the source AST. Old B2 outputs/fees/laws remain immutable saved inputs.
"""
from fractions import Fraction as F
import jump_input
import jump_model
import resource_port
from vendor import poisson_bounds as bounds
import fh_profile as profile
import fh_enclosures as enclosures
from fh_oracle import solve_at

CALL_UPPER = {
    "saved_input_admission": 1, "original_resource_budget": 1,
    "build_jump_model": 2, "build_original_contract": 2,
    "build_expanded_contract": 2, "fixed_schedule": 2,
    "finite_moments": 20, "representative_model": 20,
    "local_global_solve": 20, "round_local_bounds": 20,
    "compose_h_from_solver": 20, "intersect_h_range": 20,
    "interval_euler": 8, "round_interval_euler": 8,
    "held_policy_loss": 8, "round_policy_loss": 8,
    "final_policy_interval": 2, "post_common_optimum": 2,
    "post_common_policy": 2, "risk": 1320,
    "original_qp": 660, "sqrt": 1300, "exp": 2600,
}
SUCCESS_EXACT = {k: v for k, v in CALL_UPPER.items()
                 if k not in ("risk", "original_qp", "sqrt", "exp")}


def _pin(trace):
    return dict(trace.last_return)


def _row(row, resource, resource_pin, trace):
    label = "DEV" + str(row["index"])
    trace.case = label
    anchor = trace.call("build_jump_model", lambda: jump_model.build(row, resource, trace),
        {"row": row, "resource_return": resource_pin, "frozen_source": "jump_model.build",
         "new_horizon_profile_not_original_C0": profile.PROFILE})
    anchor_pin = _pin(trace)
    trace.check("original_saved_law_and_cash_model_admitted", anchor["admitted"] is True,
        {"anchor_return": anchor_pin, "gates": anchor["gates"]})
    args = profile.contract_arguments(anchor)
    tight = trace.call("build_original_contract", lambda: bounds.build_contract(**args),
        {"anchor_model_return": anchor_pin, "complete_arguments": args,
         "source_function": "poisson_bounds.build_contract"})
    tight_pin = _pin(trace)
    expanded = trace.call("build_expanded_contract", lambda: profile.expand_contract(
        tight, anchor, resource, tight_pin),
        {"original_contract_return": tight_pin, "anchor_model_return": anchor_pin,
         "resource_return": resource_pin, "fixed_optimal_box": profile.OPTIMAL_BOX,
         "fixed_common_policy_box": profile.ALL_POLICY_BOX})
    contract_pin = _pin(trace)
    contract = expanded["contract"]
    trace.check("complete_common_policy_domain_and_fixed_coefficients", expanded["admitted"] is True
        and all(expanded["gates"].values()) and all(expanded["prior_analytic_checks"].values()),
        {"expanded_contract_return": contract_pin})
    schedule = trace.call("fixed_schedule", lambda: bounds.fixed_schedule(contract, profile.STEPS),
        {"expanded_contract_return": contract_pin, "steps": profile.STEPS,
         "horizon": profile.HORIZON, "no_auto_refinement": True})
    schedule_pin = _pin(trace)
    step = schedule["step"]
    trace.check("predeclared_quarter_horizon_four_cells", schedule["steps"] == 4
        and step == F(1, 16) and schedule["times"] == tuple(F(j, 16) for j in range(5))
        and step * contract["optimal"]["K"] <= F(31, 256),
        {"schedule_return": schedule_pin})
    current = (contract["stop"], contract["stop"])
    D = F()
    cells = []
    point_total = 0
    for j in range(profile.STEPS):
        trace.case = label + "/CELL" + str(j)
        prior_current, prior_D = current, D
        left, right = current
        centre = (left + right) / 2
        asked = (("left", left), ("right", right), ("centre", centre))
        by_value, roles, references = {}, {}, {}
        actual_points = []
        # Exact within-cell reuse only; every alias binds a complete original.
        for role, value in asked:
            if value not in by_value:
                point_id = label + "/CELL" + str(j) + "/POINT" + str(len(by_value))
                oracle, pin = solve_at(contract, anchor, value, point_id, contract_pin, trace)
                by_value[value] = (oracle, pin)
                actual_points.append({"point_id": point_id, "at": value, "complete_return": pin})
                point_total += 1
            roles[role], references[role] = by_value[value]
        expected_points = 1 if j == 0 else 3
        trace.check("exact_points_and_first_cell_alias", len(actual_points) == expected_points
            and all(roles[k]["at"] == value for k, value in asked)
            and (left == right if j == 0 else left < centre < right),
            {"requested_points": asked, "distinct_points": tuple(actual_points),
             "role_return_references": references, "expected_points": expected_points})
        selected = roles["centre"]
        rates = selected["rates"]
        usage = selected["resource_usage"]
        trace.check("same_fully_retained_feasible_witness_for_entire_cell",
            all(F() <= x <= F(1) for x in rates) and sum(rates, F()) <= 1
            and set(usage) == set(resource["remaining"])
            and all(usage[k] <= resource["remaining"][k] for k in usage)
            and selected["selected_policy_gap_upper"] >= selected["raw_selected_policy_gap_upper"] >= 0,
            {"selected_oracle_return": references["centre"], "rates": rates,
             "usage": usage, "resource_remaining": resource["remaining"]})
        evolved = trace.call("interval_euler", lambda: bounds.interval_euler_step(
            contract, current, step, roles["left"]["H"], roles["right"]["H"]),
            {"contract_return": contract_pin, "current": current, "step": step,
             "left_oracle_return": references["left"], "right_oracle_return": references["right"]})
        evolved_pin = _pin(trace)
        rounded = trace.call("round_interval_euler", lambda: enclosures.round_euler(
            contract, evolved, evolved_pin),
            {"contract_return": contract_pin, "original_euler_return": evolved_pin, "bits": 192})
        rounded_pin = _pin(trace)
        E = max(centre - left, right - centre)
        gap = selected["selected_policy_gap_upper"]
        lost = trace.call("held_policy_loss", lambda: bounds.held_policy_loss_step(
            contract, D, E, step, gap, mode=profile.LOSS_MODE),
            {"contract_return": contract_pin, "prior_loss_upper": D, "anchor_error": E,
             "step": step, "local_gap_upper": gap, "selected_oracle_return": references["centre"],
             "held_rates": rates, "mode": profile.LOSS_MODE,
             "centre_rounding_displacement": F()})
        lost_pin = _pin(trace)
        rounded_loss = trace.call("round_policy_loss", lambda: enclosures.round_loss(lost, lost_pin),
            {"original_loss_return": lost_pin, "bits": 192})
        loss_pin = _pin(trace)
        current, D = rounded["next"], rounded_loss["next_loss_upper"]
        interval = (schedule["times"][j], schedule["times"][j+1])
        calendar = (profile.HORIZON - interval[1], profile.HORIZON - interval[0])
        cell = {"schema": profile.PROFILE + ".cell", "index": j,
            "remaining_time_interval": interval, "calendar_time_interval": calendar,
            "current_optimal_interval": prior_current, "centre": centre,
            "centre_rounding_displacement": F(), "true_optimal_to_anchor_bound": E,
            "role_return_references": references, "distinct_points": tuple(actual_points),
            "selected_oracle_return": references["centre"], "rates_held_for_whole_cell": rates,
            "selected_true_control_gap_upper": gap,
            "raw_euler_return": evolved_pin, "rounded_euler_return": rounded_pin,
            "next_optimal_interval": current, "prior_held_policy_loss_upper": prior_D,
            "raw_held_loss_return": lost_pin, "rounded_held_loss_return": loss_pin,
            "next_held_policy_loss_upper": D,
            "actual_policy_common_domain": profile.ALL_POLICY_BOX,
            "no_action_mixture_or_online_extra_information": True}
        cell_pin = trace.save("intermediate_return", "complete_finite_horizon_cell", cell)
        trace.check("rounded_time_enclosure_contains_original_and_stays_in_proved_box",
            profile.OPTIMAL_BOX[0] <= current[0] <= evolved["next"][0]
            <= evolved["next"][1] <= current[1] <= profile.OPTIMAL_BOX[1]
            and current[1] - current[0] <= rounded["width_upper_including_rounding"],
            {"complete_cell_return": cell_pin})
        trace.check("held_policy_loss_rounded_up_and_calendar_time_reversed",
            D >= lost["next_loss_upper"] >= 0 and lost["prior_loss_upper"] == prior_D
            and lost["policy_common_box"] == profile.ALL_POLICY_BOX
            and calendar[1] - calendar[0] == step and calendar[0] == profile.HORIZON - interval[1],
            {"complete_cell_return": cell_pin})
        cells.append({"cell": cell, "complete_return": cell_pin})
    return _finish_row(row, contract, anchor, anchor_pin, tight_pin, contract_pin,
                       schedule_pin, current, D, cells, point_total, trace)


def _finish_row(row, contract, anchor, anchor_pin, tight_pin, contract_pin,
                schedule_pin, current, D, cells, point_total, trace):
    trace.case = "DEV" + str(row["index"]) + "/FINAL"
    step_pins = tuple(x["complete_return"] for x in cells)
    policy = trace.call("final_policy_interval", lambda: enclosures.final_policy_interval(
        contract, current, D, step_pins),
        {"contract_return": contract_pin, "optimal_value_interval": current,
         "real_policy_loss_upper": D, "complete_cell_returns": step_pins})
    policy_pin = _pin(trace)
    common = contract["common_fee_outside_driver"]
    optimum_net = trace.call("post_common_optimum", lambda: bounds.subtract_outside_fee(
        current, (common, common)),
        {"contract_return": contract_pin, "internal_optimum": current,
         "same_outside_fee": (common, common)})
    optimum_pin = _pin(trace)
    policy_net = trace.call("post_common_policy", lambda: bounds.subtract_outside_fee(
        policy["held_policy_interval"], (common, common)),
        {"contract_return": contract_pin, "real_policy_interval_return": policy_pin,
         "same_outside_fee": (common, common)})
    policy_net_pin = _pin(trace)
    calendar_schedule = tuple({"calendar_time_interval": x["cell"]["calendar_time_interval"],
        "rates": x["cell"]["rates_held_for_whole_cell"],
        "original_remaining_time_cell": x["cell"]["index"],
        "witness_return": x["cell"]["selected_oracle_return"],
        "complete_cell_return": x["complete_return"]} for x in reversed(cells))
    result = {"schema": profile.PROFILE + ".row", "episode_id": row["episode_id"],
        "row_identity": row["row_identity"], "packet_identity": row["packet_identity"],
        "original_anchor_model_return": anchor_pin, "original_tight_contract_return": tight_pin,
        "new_expanded_contract_return": contract_pin, "fixed_schedule_return": schedule_pin,
        "remaining_time_cells": tuple(cells), "calendar_time_held_policy": calendar_schedule,
        "distinct_new_local_oracles": point_total, "optimal_internal_value_interval": current,
        "real_held_policy_value_interval": policy["held_policy_interval"],
        "optimal_minus_held_policy_upper": D, "outside_common_fee": common,
        "optimal_net_value_interval": optimum_net["external_value"],
        "real_held_policy_net_value_interval": policy_net["external_value"],
        "final_policy_interval_return": policy_pin, "optimum_post_fee_return": optimum_pin,
        "policy_post_fee_return": policy_net_pin,
        "saved_immediate_Static15_gross": contract["stop"],
        "saved_immediate_Static15_net_in_same_common_coordinate": contract["stop"] - common,
        "immediate_Stop_is_not_in_this_ODE_control_set": True,
        "actual_clocks_sampled_or_generator_executed": False,
        "new_recursive_utility_is_not_original_C0_or_Brownian_target": True,
        "full_optimal_value_enclosure_and_feasible_calendar_policy_certificate": True,
        "exact_optimal_feedback_or_uniqueness_claimed": False,
        "policy_value_ODE_separately_numerically_solved": False}
    result_pin = trace.save("intermediate_return", "complete_finite_horizon_row", result)
    trace.check("four_cells_partition_calendar_and_remaining_time", point_total == 10
        and len(calendar_schedule) == 4
        and calendar_schedule[0]["calendar_time_interval"][0] == 0
        and calendar_schedule[-1]["calendar_time_interval"][1] == profile.HORIZON
        and all(a["calendar_time_interval"][1] == b["calendar_time_interval"][0]
                for a, b in zip(calendar_schedule, calendar_schedule[1:])),
        {"row_return": result_pin, "calendar_time_schedule": calendar_schedule})
    trace.check("common_fee_deducted_once_after_each_full_horizon_value",
        optimum_net["external_value"] == tuple(x - common for x in current)
        and policy_net["external_value"] == tuple(x - common for x in policy["held_policy_interval"])
        and common == anchor["old_cash_common"], {"row_return": result_pin})
    trace.check("real_policy_value_and_regret_use_complete_shared_domain",
        D >= 0 and policy["raw_held_policy_interval"] == (current[0] - D, current[1])
        and profile.ALL_POLICY_BOX[0] <= policy["held_policy_interval"][0]
        <= policy["held_policy_interval"][1] <= profile.ALL_POLICY_BOX[1],
        {"row_return": result_pin, "loss_mode": profile.LOSS_MODE})
    trace.check("new_finite_model_scope_keeps_original_targets_and_fees",
        result["actual_clocks_sampled_or_generator_executed"] is False
        and result["new_recursive_utility_is_not_original_C0_or_Brownian_target"] is True
        and result["immediate_Stop_is_not_in_this_ODE_control_set"] is True,
        {"row_return": result_pin, "original_cash_identity_return": anchor_pin})
    return result, result_pin


def evaluate(raw, trace):
    trace.case = "INPUT"
    admitted = trace.call("saved_input_admission", lambda: jump_input.admit(raw),
        {"whole_original_bytes": jump_input.RESULT_BYTES, "whole_original_sha256": jump_input.RESULT_SHA,
         "complete_original_already_retained_as": "INPUT_B2_RESULT.original.json"})
    input_pin = _pin(trace)
    resource = trace.call("original_resource_budget", lambda: resource_port.budget(4),
        {"source_function": "resource_port.budget", "text_slots": 4,
         "rate_meaning": "opportunity-time intensity, not an action probability"})
    resource_pin = _pin(trace)
    trace.check("same_fixed_two_exposed_development_rows", len(admitted["rows"]) == 2
        and tuple(x["episode_id"] for x in admitted["rows"]) == jump_input.EPISODES,
        {"input_return": input_pin, "episodes": jump_input.EPISODES})
    rows = tuple(_row(row, resource, resource_pin, trace) for row in admitted["rows"])
    trace.case = "FINAL"
    counts = trace.counts()
    actual = {k: v["requested"] for k, v in counts["roles"].items()}
    trace.check("actual_boundaries_match_predeclared_success_and_backend_limits",
        set(actual) <= set(CALL_UPPER)
        and all(actual.get(k, 0) == v for k, v in SUCCESS_EXACT.items())
        and all(actual.get(k, 0) <= v for k, v in CALL_UPPER.items())
        and actual.get("risk", 0) == 2 * actual.get("original_qp", 0)
        and actual.get("exp", 0) == 2 * actual.get("sqrt", 0)
        and counts["requested"] == counts["attempted"] == counts["returned"] == counts["retained"]
        and counts["expected_exceptions"] == 0 and counts["checks"] == 47,
        {"actual_before_final_check": counts, "success_exact": SUCCESS_EXACT, "maximum": CALL_UPPER})
    return {"schema": profile.PROFILE + ".complete-return", "rows": tuple(x[0] for x in rows),
        "complete_row_returns": tuple(x[1] for x in rows), "input_return": input_pin,
        "resource_return": resource_pin, "counts": trace.counts(), "cases": 2,
        "horizon": profile.HORIZON, "steps_per_row": profile.STEPS,
        "new_local_oracles": 20, "ordinary_success_checks": 48,
        "named_boundary_maximum": sum(CALL_UPPER.values()), "call_upper_by_role": CALL_UPPER,
        "success_exact_by_role": SUCCESS_EXACT,
        "candidate_model_native_codec_new_target_H_Git_Rust_calls": 0,
        "all_new_fraction_risk_QP_and_interval_Euler_work_counted_in_this_run": True,
        "not_every_Python_operation_is_a_named_boundary": True,
        "post_supervision_development_only_not_N7_or_new_generalization": True,
        "no_parameter_step_grid_or_precision_adaptation": True,
        "independent_absorbing_Poisson_model_not_original_full_generation_optimum": True,
        "final_success_requires_full_typed_readback_archive_receipt_and_normal": True}
