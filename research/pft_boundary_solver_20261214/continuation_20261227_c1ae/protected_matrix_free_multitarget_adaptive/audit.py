"""Independent scalar-forward / finite-difference qualification only.

Dense reference matrices in this module never enter the actual solver.
"""

import hashlib
import math

import numpy as np

from adapter import BudgetExceeded, Ledger, SnapshotMismatch, require_same_snapshot


def scalar_reference(model, theta, purpose="audit"):
    """Different reduction path from the vectorized scientific implementation."""
    with model.ledger.operation("independent_scalar_forward", rows=len(model.z)):
        model.ledger.add("independent_scalar_forward_" + purpose)
        values = []
        for z in model.z:
            hidden = [
                math.tanh(math.fsum(float(theta[5*h+k] * z[k]) for k in range(5)))
                for h in range(3)
            ]
            for group in range(3):
                values.append(math.fsum(
                    float(theta[15 + 3*group+h]) * hidden[h] for h in range(3)
                ) + float(theta[24 + group]))
        return np.asarray(values, dtype=np.float64)


class IndependentAudit:
    def __init__(self, model, protocol):
        self.model = model
        self.protocol = protocol
        self.cache = {}
        self.point_records = []

    def point(self, theta):
        theta = np.asarray(theta, dtype=np.float64)
        key = hashlib.sha256(theta.tobytes()).hexdigest()
        if key in self.cache:
            self.model.ledger.add("independent_derivative_cache_hits")
            return self.cache[key]
        settings = self.protocol["independent_checks"]
        base = scalar_reference(self.model, theta, "derivative_base")
        step = settings["finite_difference_step"]
        columns = []
        for coordinate in range(27):
            delta = np.zeros(27, dtype=np.float64)
            delta[coordinate] = step
            upper = scalar_reference(self.model, theta + delta, "finite_difference")
            lower = scalar_reference(self.model, theta - delta, "finite_difference")
            columns.append((upper - lower) / (2.0 * step))
        reference = np.column_stack(columns)
        linear = self.model.linearize(theta, self.model.all_rows, "independent_derivative_check")
        jvp_errors = []
        for column in np.eye(27):
            jvp_errors.append(float(np.max(np.abs(linear.jvp(column) - reference @ column))))
        vjp_errors = []
        for seed in np.eye(linear.output_size):
            vjp_errors.append(float(np.max(np.abs(linear.vjp(seed) - reference.T @ seed))))
        direction = np.linspace(-0.7, 0.9, 27, dtype=np.float64)
        direction /= np.linalg.norm(direction)
        seed = np.linspace(0.8, -0.4, linear.output_size, dtype=np.float64)
        seed /= np.linalg.norm(seed)
        adjoint = abs(float(seed @ linear.jvp(direction) - direction @ linear.vjp(seed)))
        D = reference[:3]
        with self.model.ledger.operation("independent_projection_solve"):
            projection = np.eye(27) - D.T @ np.linalg.solve(D @ D.T, D)
        record = {
            "theta_sha256": key,
            "jvp_max_absolute_error": max(jvp_errors),
            "vjp_max_absolute_error": max(vjp_errors),
            "adjoint_dot_absolute_error": adjoint,
            "scalar_forward_max_absolute_error": float(np.max(np.abs(base - linear.value))),
            "dense_reference_jacobian_shape": list(reference.shape),
            "dense_reference_jacobian_bytes": int(reference.nbytes),
            "dense_reference_projection_bytes": int(projection.nbytes),
        }
        self.point_records.append(record)
        result = {"value": base, "J": reference, "P": projection, "record": record}
        self.cache[key] = result
        return result


def guard_checks(model, theta0, protocol):
    ledger = model.ledger
    checks = {}
    left = model.linearize(theta0, model.target_rows, "stale_guard_current")
    stale = theta0.copy()
    stale[0] += 0.001
    right = model.linearize(stale, (0,), "stale_guard_different_actual_point")
    try:
        require_same_snapshot(left, right)
        checks["stale_actual_linearization_rejected"] = False
    except SnapshotMismatch:
        checks["stale_actual_linearization_rejected"] = True
    empty = Ledger(0)
    reached_numerical_body = False
    try:
        with empty.operation("zero_budget_guard"):
            reached_numerical_body = True
        checks["zero_budget_rejected_before_work"] = False
    except BudgetExceeded:
        checks["zero_budget_rejected_before_work"] = not reached_numerical_body
    ledger.add("fixed_guard_checks", len(checks))
    return {"checks": checks, "zero_budget_ledger": empty.snapshot()}


def audit_case(case, solution, baseline, protocol, case_spec):
    model = case["model"]
    settings = protocol["solver"]
    tolerances = protocol["independent_checks"]
    theta0 = case["theta0"]
    target = case["target"]
    protected = case["protected"]
    auditor = IndependentAudit(model, protocol)
    initial = auditor.point(theta0)
    final_theta = np.asarray(solution["theta"], dtype=np.float64)
    final = auditor.point(final_theta)
    final_residual = final["value"][3:] - target
    final_protection = final["value"][:3] - protected
    final_gradient = final["J"][3:].T @ final_residual
    checks = {
        "expected_solver_status": solution["status"] == case_spec["expected_status"],
        "all_27_coordinates_admitted": (
            solution["all_parameter_coordinates"] == 27
            and solution["fixed_intervention_basis"] is None
        ),
        "fixed_witness_preserves_protection": (
            case["witness_protection_residual"] <= settings["protection_l2_tolerance"]
        ),
        "fixed_witness_inside_parameter_ball": (
            case["witness_edit_norm"] <= settings["parameter_ball_radius"]
        ),
        "target_is_nontrivial_at_initial_point": (
            np.linalg.norm(initial["value"][3:] - target) > settings["target_l2_tolerance"]
        ),
        "returned_candidate_inside_parameter_ball": (
            np.linalg.norm(final_theta - theta0) <= settings["parameter_ball_radius"]
        ),
    }
    step_records = []
    damping_schedule_records = []
    native_initial_residual = float(solution["history"][0]["target_residual_l2"])
    independent_initial_residual = float(np.linalg.norm(initial["value"][3:] - target))
    native_initial_values = np.asarray(solution["history"][0]["target"])
    initial_forward_gap = float(np.max(np.abs(native_initial_values - initial["value"][3:])))
    recomputed_native_initial_residual = float(np.linalg.norm(native_initial_values - target))
    initial_norm_rounding_allowance = settings["linear_arithmetic_slack_factor"] * np.finfo(float).eps * (
        abs(native_initial_residual) + abs(recomputed_native_initial_residual)
    )
    initial_residual_identity_pass = (
        solution["initial_target_residual_l2"] == native_initial_residual
        and abs(native_initial_residual - recomputed_native_initial_residual) <= initial_norm_rounding_allowance
    )
    normal_reference_errors = []
    normal_envelope_excess = []
    normal_domain_passes = []
    normal_formula_errors = []
    normal_update_errors = []
    armijo_passes = []
    actual_nonlinear_correction = False
    for row in solution["iterations"]:
        before = np.asarray(row["theta_before"])
        local = auditor.point(before)
        damping = row["damping"]
        used_damping = damping["mu_used"]
        with model.ledger.operation("independent_damping_schedule"):
            base_damping = float(settings["search_damping"])
            native_current_residual = float(np.linalg.norm(np.asarray(row["target_before"]) - target))
            independent_current_residual = float(np.linalg.norm(local["value"][3:] - target))
            current_forward_gap = float(np.max(np.abs(np.asarray(row["target_before"]) - local["value"][3:])))
            valid_inputs = (
                native_initial_residual > 0.0 and independent_initial_residual > 0.0
                and used_damping is not None and np.isfinite(used_damping) and used_damping > 0.0
            )
            if valid_inputs:
                expected_native = base_damping * min(1.0, native_current_residual / native_initial_residual)
                expected_independent = base_damping * min(1.0, independent_current_residual / independent_initial_residual)
                # Both residual norms may differ by at most this fixed forward
                # comparison allowance. min(1,x) is 1-Lipschitz.
                residual_allowance = tolerances["forward_reference_absolute_tolerance"] * np.sqrt(float(target.size))
                rounding_allowance = settings["linear_arithmetic_slack_factor"] * np.finfo(float).eps * (
                    abs(used_damping) + abs(expected_native) + abs(expected_independent)
                )
                independent_allowance = base_damping * residual_allowance * (
                    1.0 / native_initial_residual
                    + independent_current_residual / (native_initial_residual * independent_initial_residual)
                ) + rounding_allowance
                observation_rounding_allowance = settings["linear_arithmetic_slack_factor"] * np.finfo(float).eps * (
                    abs(damping["current_residual_l2"]) + abs(native_current_residual)
                )
                expected_ratio = native_current_residual / native_initial_residual
                ratio_rounding_allowance = settings["linear_arithmetic_slack_factor"] * np.finfo(float).eps * (
                    abs(damping["residual_ratio"]) + abs(expected_ratio)
                )
                native_pass = (
                    damping["status"] == "FINITE_POSITIVE" and damping["used_in_cg"]
                    and damping["mu0"] == base_damping
                    and damping["initial_residual_l2"] == native_initial_residual
                    and abs(damping["current_residual_l2"] - native_current_residual) <= observation_rounding_allowance
                    and abs(damping["residual_ratio"] - expected_ratio) <= ratio_rounding_allowance
                    and abs(used_damping - expected_native) <= rounding_allowance
                )
                independent_pass = abs(used_damping - expected_independent) <= independent_allowance
            else:
                expected_native = expected_independent = None
                residual_allowance = rounding_allowance = independent_allowance = None
                observation_rounding_allowance = ratio_rounding_allowance = None
                native_pass = independent_pass = False
            damping_schedule_records.append({
                "outer_iteration": row["outer_iteration"],
                "mu_used": used_damping,
                "expected_from_native_observations": expected_native,
                "expected_from_independent_forward": expected_independent,
                "native_current_residual_l2": native_current_residual,
                "independent_current_residual_l2": independent_current_residual,
                "native_vs_independent_forward_maximum_gap": current_forward_gap,
                "residual_norm_comparison_allowance": residual_allowance,
                "schedule_rounding_allowance": rounding_allowance,
                "native_observation_rounding_allowance": observation_rounding_allowance,
                "native_ratio_rounding_allowance": ratio_rounding_allowance,
                "independent_schedule_comparison_allowance": independent_allowance,
                "native_schedule_pass": bool(native_pass),
                "independent_schedule_pass": bool(independent_pass),
            })
        if "raw_step" not in row:
            continue
        J = local["J"][3:]
        D = local["J"][:3]
        P = local["P"]
        error = local["value"][3:] - target
        gradient = J.T @ error
        step = np.asarray(row["raw_step"])
        true_projected = P @ (J.T @ (J @ step) + used_damping * step + gradient)
        logged = np.asarray(row["cg"].get("true_projected_residual", []))
        last = row["cg"]["history"][-1]
        expected_relative_threshold = settings["projected_linear_relative_factor"] * used_damping * float(np.linalg.norm(step))
        threshold_rounding_allowance = settings["linear_arithmetic_slack_factor"] * np.finfo(float).eps * (
            abs(expected_relative_threshold) + abs(last["relative_threshold"])
        )
        step_records.append({
            "outer_iteration": row["outer_iteration"],
            "mu_used": used_damping,
            "cg_recorded_arithmetic_slack": last["linear_arithmetic_slack"],
            "expected_mu_scaled_relative_threshold": expected_relative_threshold,
            "relative_threshold_comparison_allowance": threshold_rounding_allowance,
            "relative_threshold_uses_recorded_mu": abs(last["relative_threshold"] - expected_relative_threshold) <= threshold_rounding_allowance,
            "independent_projected_linear_residual_l2": float(np.linalg.norm(true_projected)),
            "logged_residual_vector_difference_l2": (
                float(np.linalg.norm(true_projected - logged)) if logged.shape == (27,) else None
            ),
            "independent_tangent_residual_l2": float(np.linalg.norm(D @ step)),
            "independent_gradient_difference_l2": float(np.linalg.norm(gradient - row["gradient"])),
            "true_projected_residual_pass": (
                np.linalg.norm(true_projected)
                <= last["relative_threshold"] + last["linear_arithmetic_slack"]
                + tolerances["projected_linear_reference_absolute_tolerance"]
            ),
            "tangent_pass": (
                np.linalg.norm(D @ step)
                <= last["tangent_tolerance"] + tolerances["tangent_reference_absolute_tolerance"]
            ),
            "descent_pass": float(gradient @ step) < 0.0,
        })
        with model.ledger.operation("independent_normal_map_solve"):
            normal_map = D.T @ np.linalg.solve(D @ D.T, np.eye(3))
        for trial in row["line_search"]:
            alpha = trial["alpha"]
            previous = None
            normal_history = trial["normal_history"]
            for normal_row in normal_history:
                candidate = np.asarray(normal_row["theta"])
                actual = scalar_reference(model, candidate, "normal_replay")
                observed = np.asarray(normal_row["protection"])
                reference_error = float(np.max(np.abs(actual[:3] - observed)))
                normal_reference_errors.append(reference_error)
                normal = np.asarray(normal_row["normal"])
                dual = np.asarray(normal_row["dual"])
                normal_formula_errors.append(float(np.linalg.norm(normal - normal_map @ dual)))
                normal_domain_passes.append(
                    np.linalg.norm(candidate - theta0) <= settings["parameter_ball_radius"]
                    and np.max(np.abs(candidate - (before + alpha * step + normal)))
                    <= tolerances["forward_reference_absolute_tolerance"]
                )
                if normal_row["iteration"] == 0:
                    normal_envelope_excess.append(
                        float(np.linalg.norm(actual[:3] - protected))
                        - trial["initial_protection_envelope"]
                    )
                if previous is not None:
                    expected_dual = np.asarray(previous["dual"]) - (
                        np.asarray(previous["protection"]) - protected
                    )
                    normal_update_errors.append(float(np.linalg.norm(dual - expected_dual)))
                previous = normal_row
            if normal_history:
                actual_nonlinear_correction |= (
                    len(normal_history) > 1
                    and normal_history[0]["protection_residual_l2"]
                    > settings["protection_l2_tolerance"]
                )
            if trial["status"] == "ACCEPTED":
                candidate = np.asarray(trial["theta_candidate"])
                actual = scalar_reference(model, candidate, "accepted_armijo_replay")
                after_error = actual[3:] - target
                after_objective = 0.5 * float(after_error @ after_error)
                before_objective = 0.5 * float(error @ error)
                right = before_objective + settings["armijo_factor"] * alpha * float(gradient @ step)
                # Independent derivative and forward discrepancy are exposed
                # separately; only the predeclared numerical slack is used.
                armijo_passes.append(
                    after_objective <= right + trial["armijo_arithmetic_slack"]
                    and np.linalg.norm(actual[:3] - protected)
                    <= settings["protection_l2_tolerance"]
                    + tolerances["forward_reference_absolute_tolerance"] * np.sqrt(3.0)
                )
    records = auditor.point_records
    checks.update({
        "adaptive_initial_residual_identity": initial_residual_identity_pass,
        "adaptive_native_forward_matches_independent": (
            initial_forward_gap <= tolerances["forward_reference_absolute_tolerance"]
            and all(row["native_vs_independent_forward_maximum_gap"] <= tolerances["forward_reference_absolute_tolerance"] for row in damping_schedule_records)
        ),
        "adaptive_mu_native_schedule_checked": all(row["native_schedule_pass"] for row in damping_schedule_records),
        "adaptive_mu_independent_forward_schedule_checked": all(row["independent_schedule_pass"] for row in damping_schedule_records),
        "adaptive_mu_trace_matches_cg_attempts": (
            [row for row in solution["damping_schedule"]["history"] if row["used_in_cg"]]
            == [row["damping"] for row in solution["iterations"]]
        ),
        "adaptive_cg_threshold_uses_recorded_mu": all(row["relative_threshold_uses_recorded_mu"] for row in step_records),
        "all_coordinate_jvp_checked": all(
            row["jvp_max_absolute_error"] <= tolerances["full_coordinate_derivative_absolute_tolerance"]
            for row in records
        ),
        "all_output_vjp_checked": all(
            row["vjp_max_absolute_error"] <= tolerances["full_coordinate_derivative_absolute_tolerance"]
            for row in records
        ),
        "adjoint_dot_checked": all(
            row["adjoint_dot_absolute_error"] <= tolerances["adjoint_dot_absolute_tolerance"]
            for row in records
        ),
        "independent_forward_checked": all(
            row["scalar_forward_max_absolute_error"] <= tolerances["forward_reference_absolute_tolerance"]
            for row in records
        ),
        "true_projected_linear_residuals_checked": all(
            row["true_projected_residual_pass"]
            and row["logged_residual_vector_difference_l2"] is not None
            and row["logged_residual_vector_difference_l2"]
            <= tolerances["projected_linear_reference_absolute_tolerance"]
            for row in step_records
        ),
        "true_tangent_and_descent_checked": all(
            row["tangent_pass"] and row["descent_pass"]
            and row["independent_gradient_difference_l2"]
            <= tolerances["projected_linear_reference_absolute_tolerance"]
            for row in step_records
        ),
        "normal_candidates_replayed": all(
            error <= tolerances["forward_reference_absolute_tolerance"]
            for error in normal_reference_errors
        ),
        "normal_candidate_domain_checked": all(normal_domain_passes),
        "normal_initial_remainder_checked": all(
            excess <= settings["protection_l2_tolerance"] for excess in normal_envelope_excess
        ),
        "normal_map_checked_independently": all(
            error <= tolerances["tangent_reference_absolute_tolerance"]
            for error in normal_formula_errors
        ),
        "normal_fixed_point_updates_checked": all(
            error <= tolerances["forward_reference_absolute_tolerance"]
            for error in normal_update_errors
        ),
        "accepted_armijo_and_protection_checked": all(armijo_passes),
        "solver_iteration_bounds_respected": (
            len(solution["iterations"]) <= settings["max_outer_steps"]
            and all(len(row["cg"]["history"]) <= settings["max_cg_iterations"] for row in solution["iterations"])
            and all(len(row["line_search"]) <= settings["max_backtracks"] for row in solution["iterations"])
            and all(
                len(trial["normal_history"]) <= settings["max_normal_iterations"] + 1
                for row in solution["iterations"] for trial in row["line_search"]
            )
        ),
    })
    if case_spec["expected_status"] == "TARGET_MET":
        checks["final_true_target_met"] = np.linalg.norm(final_residual) <= settings["target_l2_tolerance"]
        checks["final_true_protection_met"] = (
            np.linalg.norm(final_protection) <= settings["protection_l2_tolerance"]
            + tolerances["forward_reference_absolute_tolerance"] * np.sqrt(3.0)
        )
        change_threshold = tolerances["minimum_changed_parameter_block_max_absolute"]
        checks["first_layer_actually_changed"] = np.max(np.abs(final_theta[:15] - theta0[:15])) > change_threshold
        checks["readout_actually_changed"] = np.max(np.abs(final_theta[15:] - theta0[15:])) > change_threshold
        checks["actual_nonlinear_correction_exercised"] = actual_nonlinear_correction
        checks["nonempty_accepted_iteration_evidence"] = len(armijo_passes) == solution["accepted_steps"] > 0
    else:
        checks["stationary_does_not_mean_solved"] = (
            np.linalg.norm(final_residual) > settings["target_l2_tolerance"]
            and np.linalg.norm(final["P"] @ final_gradient)
            <= settings["stationary_projected_gradient_tolerance"]
        )
        checks["stationary_case_keeps_parent"] = (
            solution["accepted_steps"] == case_spec["expected_accepted_steps"]
            and np.array_equal(final_theta, theta0)
        )
    baseline_theta = np.asarray(baseline["theta"])
    baseline_actual = scalar_reference(model, baseline_theta, "baseline_independent_replay")
    baseline_target = float(np.linalg.norm(baseline_actual[3:] - target))
    baseline_hold = float(np.linalg.norm(baseline_actual[:3] - protected))
    checks["strong_baseline_first_layer_is_fixed"] = np.array_equal(baseline_theta[:15], theta0[:15])
    checks["strong_baseline_actual_results_reported"] = (
        abs(baseline_target - baseline["target_residual_l2"])
        <= tolerances["forward_reference_absolute_tolerance"] * np.sqrt(float(target.size))
        and abs(baseline_hold - baseline["protection_residual_l2"])
        <= tolerances["forward_reference_absolute_tolerance"] * np.sqrt(3.0)
    )
    with model.ledger.operation("independent_baseline_optimality", rows=len(model.z)):
        hidden = np.asarray([
            [
                math.tanh(math.fsum(float(theta0[5*h+k] * z[k]) for k in range(5)))
                for h in range(3)
            ]
            for z in model.z
        ])
        design = np.column_stack((hidden, np.ones(len(model.z))))
        hold_row = design[0]
        hold_projection = np.eye(4) - np.outer(hold_row, hold_row) / float(hold_row @ hold_row)
        restricted = design[1:] @ hold_projection
        delta = np.vstack((
            (baseline_theta[15:24] - theta0[15:24]).reshape(3, 3).T,
            baseline_theta[24:] - theta0[24:],
        ))
        desired_shift = target.reshape(len(model.target_rows), 3) - initial["value"][3:].reshape(len(model.target_rows), 3)
        normal_equations = hold_projection @ design[1:].T @ (design[1:] @ delta - desired_shift)
        left, singular, right = np.linalg.svd(restricted, full_matrices=False)
        cutoff = protocol["baseline"]["rcond"] * float(singular[0])
        rank = int(np.count_nonzero(singular > cutoff))
        row_projection = right[:rank].T @ right[:rank]
        minimum_norm_residual = float(np.linalg.norm(delta - row_projection @ delta))
        constrained_stationarity = float(np.linalg.norm(normal_equations))
        irreducible = desired_shift - left[:, :rank] @ (left[:, :rank].T @ desired_shift)
        irreducible_residual = float(np.linalg.norm(irreducible))
        residual_projection_difference = abs(irreducible_residual - baseline_target)
        # A dual lower bound for every readout edit inside the same parameter
        # ball, even with the declared finite protection tolerance. Any dual
        # direction is valid in exact real arithmetic; no exact SVD nullspace
        # assumption is needed for this inequality.
        dual_norm = float(np.linalg.norm(irreducible))
        leakage = design[1:] @ hold_row / float(hold_row @ hold_row)
        protected_tolerance = (
            settings["protection_l2_tolerance"]
            + tolerances["forward_reference_absolute_tolerance"] * np.sqrt(3.0)
        )
        if dual_norm > 0.0:
            alignment = float(np.sum(irreducible * desired_shift))
            tangent_defect = float(np.linalg.norm(restricted.T @ irreducible))
            protection_defect = float(np.linalg.norm(leakage @ irreducible))
            readout_lower_bound = max(0.0, (
                alignment - settings["parameter_ball_radius"] * tangent_defect
                - protected_tolerance * protection_defect
            ) / dual_norm)
        else:
            alignment = tangent_defect = protection_defect = readout_lower_bound = 0.0
    checks["strong_baseline_hard_protection_met"] = (
        baseline_hold <= settings["protection_l2_tolerance"]
        + tolerances["forward_reference_absolute_tolerance"] * np.sqrt(3.0)
    )
    checks["strong_baseline_constrained_optimum_checked"] = (
        constrained_stationarity <= tolerances["baseline_optimality_absolute_tolerance"]
        and minimum_norm_residual <= tolerances["baseline_optimality_absolute_tolerance"]
        and rank == baseline["rank"]
        and residual_projection_difference <= tolerances["baseline_optimality_absolute_tolerance"]
    )
    checks["fixed_U_cannot_meet_target_in_declared_ball"] = (
        readout_lower_bound > settings["target_l2_tolerance"]
        + tolerances["baseline_optimality_absolute_tolerance"]
    )
    checks["fixed_U_unrestricted_irreducible_residual_exceeds_target"] = (
        irreducible_residual > settings["target_l2_tolerance"]
        + tolerances["baseline_optimality_absolute_tolerance"]
    )
    checks["fixed_U_maximum_allowed_rank_observed"] = rank == 3
    checks["readout_dual_bound_consistent_with_in_ball_baseline"] = (
        not (baseline["inside_same_parameter_ball"] and baseline_hold <= protected_tolerance)
        or readout_lower_bound <= baseline_target
        + tolerances["baseline_optimality_absolute_tolerance"]
    )
    with model.ledger.operation("independent_whole_ball_bounds", rows=len(model.z)):
        v_upper = math.sqrt(math.fsum(float(value) ** 2 for value in theta0[15:24])) + settings["parameter_ball_radius"]
        z_squared = [math.fsum(float(value) ** 2 for value in row) for row in model.z]
        second_bounds = [math.sqrt(value) + 4.0 / (3.0 * math.sqrt(3.0)) * v_upper * value for value in z_squared]
        scalar_bounds = {
            "protection_jacobian_lipschitz": second_bounds[0],
            "target_jacobian_lipschitz": math.sqrt(math.fsum(value * value for value in second_bounds[1:])),
            "target_jacobian_norm_upper": math.sqrt(math.fsum(4.0 + v_upper * v_upper * value for value in z_squared[1:])),
            "protection_smallest_row_singular_lower": 1.0,
        }
        bound_difference = max(abs(solution["bounds"][key] - value) for key, value in scalar_bounds.items())
        bound_tolerance = settings["linear_arithmetic_slack_factor"] * np.finfo(float).eps * (1.0 + max(scalar_bounds.values()))
    checks["whole_ball_bounds_match_scalar_formulas"] = bound_difference <= bound_tolerance
    checks["protection_bias_block_matches_identity"] = (
        np.max(np.abs(initial["J"][:3, 24:27] - np.eye(3)))
        <= tolerances["full_coordinate_derivative_absolute_tolerance"]
    )
    with model.ledger.operation("independent_full_vocabulary_check"):
        parent_logits = model.base_logits[0] + initial["value"][:3][model.groups]
        final_logits = model.base_logits[0] + final["value"][:3][model.groups]
        parent_exp = np.exp(parent_logits - np.max(parent_logits))
        final_exp = np.exp(final_logits - np.max(final_logits))
        logit_gap = float(np.max(np.abs(final_logits - parent_logits)))
        probability_gap = float(np.max(np.abs(
            final_exp / final_exp.sum() - parent_exp / parent_exp.sum()
        )))
    checks["protected_full_vocabulary_outputs_retained"] = (
        logit_gap <= settings["protection_l2_tolerance"]
        + tolerances["forward_reference_absolute_tolerance"]
        and probability_gap <= settings["protection_l2_tolerance"]
        + tolerances["forward_reference_absolute_tolerance"]
    )
    return {
        "checks": {key: bool(value) for key, value in checks.items()},
        "required_check_count": len(checks),
        "all_required_checks_passed": bool(all(checks.values())),
        "derivative_points": records,
        "accepted_step_independent_checks": step_records,
        "adaptive_damping_independent_checks": damping_schedule_records,
        "independent_initial_target_residual_l2": independent_initial_residual,
        "adaptive_initial_forward_maximum_gap": initial_forward_gap,
        "adaptive_initial_norm_rounding_allowance": initial_norm_rounding_allowance,
        "independent_final_target_residual_l2": float(np.linalg.norm(final_residual)),
        "independent_final_protection_residual_l2": float(np.linalg.norm(final_protection)),
        "independent_final_projected_gradient_l2": float(np.linalg.norm(final["P"] @ final_gradient)),
        "maximum_normal_replay_difference": max(normal_reference_errors, default=0.0),
        "maximum_normal_initial_remainder_excess": max(normal_envelope_excess, default=0.0),
        "maximum_normal_map_reference_difference": max(normal_formula_errors, default=0.0),
        "independent_baseline_target_residual_l2": baseline_target,
        "independent_baseline_protection_residual_l2": baseline_hold,
        "baseline_constrained_stationarity_residual": constrained_stationarity,
        "baseline_minimum_norm_residual": minimum_norm_residual,
        "independent_fixed_U_irreducible_residual_l2": irreducible_residual,
        "independent_fixed_U_rank": rank,
        "independent_fixed_U_singular_values": singular.tolist(),
        "baseline_irreducible_projection_difference": residual_projection_difference,
        "readout_dual_lower_bound": {
            "value": readout_lower_bound,
            "dual_direction": irreducible.tolist(),
            "independent_protected_design_row": hold_row.tolist(),
            "independent_target_design": design[1:].tolist(),
            "independent_desired_shift": desired_shift.tolist(),
            "dual_norm": dual_norm,
            "alignment": alignment,
            "tangent_defect": tangent_defect,
            "protection_defect": protection_defect,
            "parameter_ball_radius": settings["parameter_ball_radius"],
            "protection_tolerance_used": protected_tolerance,
            "separation_threshold": settings["target_l2_tolerance"] + tolerances["baseline_optimality_absolute_tolerance"],
            "scope": "Exact-real inequality evaluated in ordinary F64, not an interval lower enclosure. Independent scalar hidden features; SVD chooses a dual direction but exact orthogonality is not assumed.",
        },
        "independent_whole_ball_bound_formulas": scalar_bounds,
        "whole_ball_bound_formula_maximum_difference": bound_difference,
        "whole_ball_bound_formula_tolerance": bound_tolerance,
        "protected_full_vocabulary_logit_gap": logit_gap,
        "protected_softmax_probability_gap": probability_gap,
        "dense_reference_cache_bytes": sum(
            row["J"].nbytes + row["P"].nbytes for row in auditor.cache.values()
        ),
    }
