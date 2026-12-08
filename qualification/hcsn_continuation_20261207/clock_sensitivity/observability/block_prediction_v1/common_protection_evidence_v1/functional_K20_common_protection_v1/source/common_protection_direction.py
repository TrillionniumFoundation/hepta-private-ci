"""Choose only after all 63 original returns; no finite trial or fit."""
import numpy as np

TOLERANCE = 2e-12


def select(original, gradient, whitened, candidates, completed_masks, op):
    if completed_masks != list(range(1, 64)):
        raise RuntimeError("complete fixed support sequence required before final selection")
    if not candidates:
        op.record["status"] = "ABSTAIN_NO_ELIGIBLE_NUMERICAL_SUPPORT"
        return None
    selected = min(candidates, key=lambda item: (item["score"], item["mask"]))
    op.add("support_selection_candidates_inspected", len(candidates))
    weights = op.keep("selected_lambda", selected["lambda"])
    w = op.keep("selected_whitened_vector", selected["w"])
    op.record.update({"selected_mask": selected["mask"], "selected_score": selected["score"],
        "metric": "original_L_Ltranspose", "radius": 1.0, "radius_norm": "Euclidean_original_75D_horizontal_chart",
        "interval_certificate": False, "mathematical_infeasibility_claim": False, "predictive_fits": 0})
    product = op.mat("global_Kbar_lambda", whitened["Kbar"], weights)
    value = op.dot("global_quadratic_value", weights, product)
    margins = op.element("global_KKT_margins", "subtract", lambda: product - value, 6)
    bound = TOLERANCE * (1 + op.norm("global_Kbar_norm", whitened["Kbar"])
        + op.norm("global_Kbar_lambda_norm", product) + abs(value))
    op.add("scalar_metadata_operations", 6)
    op.record["global_KKT_machine_bound"] = bound
    op.add("input_validation_positions", 6)
    if np.any(margins < -bound):
        op.record["status"] = "ABSTAIN_GLOBAL_KKT_NUMERICALLY_UNRESOLVED"
        return None
    norm_w = op.norm("selected_w_norm", w)
    if selected["score"] == 0 or norm_w == 0:
        op.record["status"] = "ABSTAIN_ZERO_APPROXIMATE_HULL_VECTOR"
        return None
    rhs = op.element("direction_negative_whitened_rhs", "multiply", lambda: -w, 75)
    raw = op.triangular("backward_direction", original["lower"], rhs, transpose=True)
    reconstructed = op.mat("Ltranspose_times_raw_direction", original["lower"].T, raw)
    residual = op.element("direction_triangle_residual", "subtract", lambda: reconstructed - rhs, 75)
    op.backward("direction_triangle", residual, original["lower"].T, raw, rhs)
    norm_raw = op.norm("uncapped_direction_norm", raw)
    if norm_raw == 0:
        op.record["status"] = "ABSTAIN_DEGENERATE_NUMERICAL_DIRECTION"
        return None
    scale = 1.0 / norm_raw if norm_raw > 1 else 1.0
    op.add("scalar_metadata_operations", 4)
    direction = op.element("capped_horizontal_direction", "multiply", lambda: raw * scale, 75)
    norm_direction = op.norm("capped_direction_norm", direction)
    op.record.update({"radius_scale": scale, "actual_radius": norm_direction})
    if norm_direction > 1 + TOLERANCE:
        raise ArithmeticError("fixed_Euclidean_radius_machine_check")
    raw_dots = op.mat("six_original_unit_directional_dots", gradient["raw"].T, direction)
    relative_dots = op.mat("six_relative_unit_directional_dots", gradient["relative"].T, direction)
    all_checks = []
    for name, values, dots in (("raw", gradient["raw"], raw_dots),
                              ("relative", gradient["relative"], relative_dots)):
        guards = op.keep(name + "_machine_dot_guards", np.zeros(6, dtype=np.float64))
        checks = []
        for index in range(6):
            norm = op.norm(f"{name}_gradient{index}_norm", values[:, index])
            guards[index] = -TOLERANCE * norm * norm_direction
            op.add("scalar_metadata_operations", 4)
            checks.append(bool(dots[index] < guards[index]))
        op.record[name + "_six_dot_checks"] = checks
        all_checks.extend(checks)
    if not all(all_checks):
        op.record["status"] = "ABSTAIN_MACHINE_DOT_MARGIN_UNRESOLVED"
        return None
    mapped = op.mat("mapped_direction_vector", original["tangent"], direction)
    proposal = op.keep("mapped_direction", mapped.reshape(28, 3))
    op.add("new_direction_proposals", 1)
    op.record.update({"status": "APPROXIMATE_COMMON_DESCENT_PROPOSAL", "new_direction_proposals": 1,
        "finite_trial_or_fit_performed": False, "future_queried": False,
        "must_still_pass_original_finite_J_and_all_protection_gates": True})
    return proposal
