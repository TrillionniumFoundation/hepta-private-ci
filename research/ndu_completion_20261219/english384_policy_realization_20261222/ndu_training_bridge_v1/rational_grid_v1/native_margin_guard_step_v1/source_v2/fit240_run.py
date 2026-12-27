"""One fixed policy-guarded step; no search, new teacher, or rollout."""
import platform
import sys
from fit240_exact import Exact, Q, ZERO, wire
from fit240_inputs import admit, canonical, pin
from fit240_objective import objective
from fit240_geometry import geometry, coefficients, scalar_profile, RHO
from fit240_reader import native_exports, native_readout
from fit240_policy_guard import policy_margin_guard

OBJECTIVE = {
    "schema": "hepta.FIT240.grid-safe-surrogate-objective.v1",
    "rows": 240, "actions": 4, "parameters": 3204,
    "tau": ["1", "64"], "delta": ["3", str(Q)], "rho": wire(RHO),
    "formula": "sum_s w_s sum_legal_b!=target [1-(z_target-z_b-delta)/tau]_+^2",
    "weights": "saved exact lambda/Lambda, normalized once",
    "gradient": "one deterministic full gradient; no RNG",
    "sampling_branches": 1, "batch_size": 1,
    "moment": "exact squared full-gradient norm",
    "eta_cap_before_geometry": ["1", "64"],
    "rounding": "one coordinatewise signed nearest ties-even update",
    "no_retuning_or_second_candidate": True,
}
NORMALIZATION = {
    "schema": "hepta.FIT240.grid-safe-normalization.v1", "Q": Q,
    "features": "800 retained integer words divided by Q, then exact bias feature 1",
    "parameters": "4 columns of 800 Q24 integer weights plus Q24 bias",
    "loss_logits": "continuous affine score, no division by64",
    "native": "original two side RNE plus control-and-bias RNE, clip Q/16, scale16384",
    "domain": {"side_l2": ["1", "8"], "control_l1": ["1", "2"], "bias_abs": ["1", "8"]},
}


def rounded_candidate(columns, calculation, eta, R, out):
    out.update(complete=False, attempted_coordinates=0, returned_coordinates=0,
               rounded_columns=[[] for _ in range(4)],
               ideal_parameter_numerators=[[] for _ in range(4)],
               rounding_error_numerators=[[] for _ in range(4)])
    denominator = R.mul(eta[1], calculation["gradient_denominator"])
    theta_denominator = R.mul(Q, denominator)
    out.update(ideal_parameter_common_denominator=str(theta_denominator),
               rounding_error_common_denominator=str(theta_denominator))
    square = 0
    for a in range(4):
        for j in range(801):
            out["attempted_coordinates"] += 1
            numerator = R.sub(R.mul(columns[a][j], denominator),
                              R.mul(R.mul(Q, eta[0]),
                                    calculation["gradient_numerators"][a][j]))
            out["ideal_parameter_numerators"][a].append(str(numerator))
            actual = R.rne((numerator, denominator))
            out["returned_coordinates"] += 1
            out["rounded_columns"][a].append(actual)
            error = R.sub(R.mul(actual, denominator), numerator)
            out["rounding_error_numerators"][a].append(str(error))
            R.need(R.compare(R.mul(2, abs(error)), denominator) <= 0,
                   "coordinate_half_tick_rounding")
            square = R.add(square, R.mul(error, error))
    actual_radius_squared = R.rational(
        square, R.mul(theta_denominator, theta_denominator))
    R.need(out["returned_coordinates"] == 3204
           and R.cmp(actual_radius_squared, R.times(RHO, RHO)) <= 0,
           "full_uniform_rounding_ball")
    out.update(complete=True, actual_rounding_radius_squared=wire(actual_radius_squared),
               baseline_changed=out["rounded_columns"] != columns)
    return out["rounded_columns"]


def run_update(capture_raw, weights_raw, source_freeze_pin, save, deadline, state):
    R, P = Exact(deadline), Exact(deadline, profile=True)
    state.update(schema="hepta.FIT240.grid-safe-update.v2", complete=False,
                 status="running", phases={}, first_error=None, current_phase=None,
                 arithmetic=R.work, profile_arithmetic=P.work,
                 arithmetic_caps=R.limits, profile_caps=P.limits,
                 random_draws=0, updates_attempted=0, updates_completed=0,
                 gradient_evaluations=0, no_op=False,
                 teacher_calls=0, encoder_calls=0, task_fit_calls=0,
                 graph_or_flow_calls=0, real_risk_or_NDU_evaluations=0,
                 production_adopted=False, owner_check_state_calls=0,
                 policy_guard_required=True, policy_guard_verified=False)
    def phase(name):
        state["current_phase"] = name
        item = {}
        state["phases"][name] = item
        return item
    def retain(name, item, filename):
        returned_pin = save(filename, item)
        state["phases"][name] = {"complete": True, "retained": returned_pin}
        return returned_pin
    def no_op(reason, loss):
        state.update(no_op=True, status="complete_no_op", complete=True,
                     no_op_reason=reason, retained_incumbent_unchanged=True,
                     final_loss_by_parameter_identity=wire(loss),
                     guaranteed_surrogate_drop=wire(ZERO),
                     no_learning_impossibility_claimed=True,
                     new_exports=0, new_reader_rows=0,
                     old_baseline_not_reexecuted=True)
        save("DECISION.json", {
            "schema": "hepta.FIT240.grid-safe-decision.v2", "decision": "no_op",
            "reason": reason, "eta": wire(ZERO), "surrogate_bound": wire(ZERO),
            "initial_parameters": state["initial_parameters"],
            "new_candidate_or_reader_executed": False,
            "does_not_prove_task_or_actor_unlearnable": True})
        return state
    try:
        join = phase("inputs")
        rows, columns, denominator, identity = admit(capture_raw, weights_raw, R, join)
        input_pin = retain("inputs", join, "INPUT_JOIN.json")
        state["initial_parameters"] = save("BEFORE_Q24.json", {"columns_q24": columns})
        save("OBJECTIVE.json", OBJECTIVE)
        save("NORMALIZATION.json", NORMALIZATION)
        before = phase("before_objective")
        calculation = objective(rows, columns, denominator, R, before, True)
        state["gradient_evaluations"] = 1
        retain("before_objective", before, "BEFORE_OBJECTIVE.json")
        geom = phase("before_geometry")
        feasible, h = geometry(rows, columns, calculation["affine"], R, geom)
        retain("before_geometry", geom, "BEFORE_GEOMETRY.json")
        if not feasible:
            return no_op("current_Q24_point_not_in_chosen_original_C", calculation["loss"])
        coefficient_report = phase("coefficients")
        coeff = coefficients(calculation["moment"], calculation["smoothness"],
                             h, R, coefficient_report)
        retain("coefficients", coefficient_report, "COEFFICIENTS.json")
        if coeff is None:
            return no_op(coefficient_report["stop_reason"], calculation["loss"])
        guard = phase("policy_margin_guard")
        guarded_coeff = policy_margin_guard(rows, calculation, coeff, R, guard)
        guard_pin = retain("policy_margin_guard", guard, "POLICY_MARGIN_GUARD.json")
        state["policy_margin_guard"] = guard_pin
        if guarded_coeff is None:
            return no_op(guard["stop_reason"], calculation["loss"])
        prof = phase("profile")
        eta, drop = scalar_profile(guarded_coeff, P, prof)
        retain("profile", prof, "PROFILE.json")
        if eta[0] == 0:
            return no_op(prof["stop_reason"], calculation["loss"])
        state["updates_attempted"] = 1
        rounding = phase("rounding")
        candidate = rounded_candidate(columns, calculation, eta, R, rounding)
        state["rounded_candidates_returned"] = 1
        retain("rounding", rounding, "ROUNDING.json")
        after = phase("after_objective")
        evaluated = objective(rows, candidate, denominator, R, after, False)
        actual_drop = R.minus(calculation["loss"], evaluated["loss"])
        after["actual_drop"] = wire(actual_drop)
        after["robust_bound"] = wire(drop)
        R.need(R.cmp(actual_drop, drop) >= 0, "actual_loss_obeys_grid_bound")
        retain("after_objective", after, "AFTER_OBJECTIVE.json")
        final_geometry = phase("after_geometry")
        final_feasible, _ = geometry(rows, candidate, evaluated["affine"], R, final_geometry)
        R.need(final_feasible and final_geometry["native_clip_geometry_passed"],
               "actual_updated_C_and_all_four_column_clip")
        retain("after_geometry", final_geometry, "AFTER_GEOMETRY.json")
        preliminary = {"schema": "hepta.FIT240.grid-update-pre-reader.v1",
                       "columns_q24": candidate, "eta": wire(eta),
                       "loss_before": wire(calculation["loss"]),
                       "loss_after": wire(evaluated["loss"]), "actual_drop": wire(actual_drop),
                       "robust_drop_bound": wire(drop), "native_validation_pending": True,
                       "policy_margin_guard": guard_pin}
        candidate_pin = save("UPDATE_PRE_READER.json", preliminary)
        numeric = {"python": sys.version, "implementation": sys.implementation.name,
                   "machine": platform.machine(), "float_radix": sys.float_info.radix,
                   "float_mantissa_bits": sys.float_info.mant_dig,
                   "integer_arithmetic": "bounded Python int; exact rational"}
        numeric_pin = save("NUMERIC_EPOCH.json", numeric)
        provenance = {"dataset_manifest_sha256": input_pin["sha256"],
                      "training_source_sha256": source_freeze_pin["sha256"],
                      "training_result_sha256": candidate_pin["sha256"],
                      "objective_sha256": pin(canonical(OBJECTIVE))["sha256"],
                      "normalization_sha256": pin(canonical(NORMALIZATION))["sha256"],
                      "numeric_epoch_sha256": numeric_pin["sha256"]}
        exported = phase("typed_export")
        model = native_exports(candidate, identity, provenance, save, R.tick, exported)
        retain("typed_export", exported, "EXPORT_WORK.json")
        readout = phase("native_readout")
        same_policy = native_readout(model, rows, evaluated["affine"], R.tick, readout)
        retain("native_readout", readout, "READOUT_240.json")
        state.update(new_exports=8, new_reader_rows=readout["returned_score_rows"],
                     same_selected_full_table=same_policy)
        R.need(same_policy and readout["matches"] == 240 and readout["mismatches"] == 0,
               "actual_native_policy_guard_requires_all_240_matches")
        state["policy_guard_verified"] = True
        state.update(complete=True, status="complete_one_update", updates_completed=1,
                     guaranteed_surrogate_drop=wire(drop), actual_surrogate_drop=wire(actual_drop),
                     same_selected_full_table=same_policy,
                     risk_and_NDU_status="not_evaluated",
                     candidate_retained=candidate_pin, new_exports=8, new_reader_rows=240,
                     actual_update_is_not_production_adoption=True)
        save("DECISION.json", {
            "schema": "hepta.FIT240.grid-safe-decision.v2", "decision": "one_update",
            "eta": wire(eta), "surrogate_drop_bound": wire(drop), "actual_drop": wire(actual_drop),
            "same_selected_full_table": same_policy, "real_risk_or_NDU_evaluated": False,
            "policy_margin_guard": guard_pin, "policy_guard_verified": True,
            "owner_check_state_executed": False, "production_adopted": False})
        return state
    finally:
        state["arithmetic"] = R.work
        state["profile_arithmetic"] = P.work
