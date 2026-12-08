"""Six complete reduced-residual derivatives in the original fixed chart."""
import numpy as np


def gradients(original, point, op):
    r = original["r"].reshape(994, 4)
    q, u = original["target_scale"], original["output_scale"]
    op.add("input_validation_positions", 8)
    if np.any(q <= 0) or np.any(u <= 0):
        raise ArithmeticError("original positive q/u units required")
    baseline = op.keep("baseline_six", np.asarray(point["baseline_six_items"], dtype=np.float64))
    op.finite("baseline_six_finite", baseline)
    op.add("input_validation_positions", 6)
    if baseline.shape != (6,) or np.any(baseline <= 0):
        raise ArithmeticError("six fixed positive original baseline quantities required")
    ratio = op.element("q_over_u", "divide", lambda: q / u, 4)
    weights = op.element("risk_output_weights", "multiply", lambda: ratio * ratio, 4)
    z = op.keep("weighted_residual_columns", np.zeros((3976, 6), dtype=np.float64))
    view = z.reshape(994, 4, 6)
    op.assign("total_residual_column", z[:, 0], original["r"])
    for v in range(2):
        for family in range(2):
            index = 1 + v * 2 + family
            rows, columns = slice(v * 256, (v + 1) * 256), slice(family * 2, (family + 1) * 2)
            weighted = op.element(f"risk{index}_weighted_residual", "multiply",
                lambda rows=rows, columns=columns: r[rows, columns] * weights[columns], 512)
            op.assign(f"risk{index}_column_assignment", view[rows, columns, index], weighted)
    op.assign("mesh_residual_column", view[512:768, :, 5], r[512:768])
    direct = op.mat("FhT_Z", original["Fh"].T, z)
    # C order is (row, output, item), then (head, output, item).
    e = op.mat("QaT_Z_reshaped", original["Qa"].T, z.reshape(994, 24)).reshape(104, 6)
    first = op.mat("ChT_E", original["Ch"].reshape(104, 75).T, e)
    second = op.mat("Dh_E", original["Dh"], e)
    temporary = op.element("direct_minus_Ch", "subtract", lambda: direct - first, 450)
    derivative = op.element("full_half_gradient", "subtract", lambda: temporary - second, 450)
    raw = op.element("six_raw_gradients", "multiply", lambda: derivative * 2.0, 450)
    relative = op.element("six_relative_gradients", "divide", lambda: raw / baseline, 450)
    old_slopes = op.mat("old_direction_six_raw_dots", raw.T, original["direction"])
    expected = op.keep("old_direction_reference_slopes", np.asarray(point["original_six_directionals"], dtype=np.float64))
    op.finite("old_reference_slopes_finite", expected)
    errors = op.element("old_direction_slope_errors", "subtract", lambda: old_slopes - expected, 6)
    tolerances = op.element("old_direction_identity_tolerances", "identity_bound",
        lambda: 2e-12 + 2e-11 * np.maximum(np.abs(old_slopes), np.abs(expected)), 6)
    op.add("input_validation_positions", 6)
    op.record["original_direction_identity"] = bool(np.all(np.abs(errors) <= tolerances))
    op.element("total_gradient_minus_old_envelope_cache", "subtract",
        lambda: raw[:, 0] - original["cached_total_gradient"], 75)
    if not op.record["original_direction_identity"]:
        raise ArithmeticError("IDENTITY_UNRESOLVED_no_new_direction")
    upper = op.element("original_L_upper_off_diagonal", "triangle_extract",
        lambda: np.triu(original["lower"], 1), 5625)
    diagonal = op.keep("original_L_diagonal", np.diag(original["lower"]))
    op.add("input_validation_positions", 5700)
    if np.any(upper != 0) or np.any(diagonal <= 0):
        raise ArithmeticError("original lower triangle and positive diagonal required")
    op.record.update({"status": "SIX_APPROXIMATE_ORIGINAL_GRADIENTS_RETURNED",
        "interval_certificate": False, "predictive_fits": 0, "new_target_arrays": 0,
        "total_cache_gradient_difference_is_not_forced_to_zero": True,
        "complete_residual_Dh_correction_retained": True})
    return {"raw": raw, "relative": relative, "baseline": baseline}
