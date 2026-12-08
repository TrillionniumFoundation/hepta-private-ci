"""Predeclared final TRAIN metrics and common gradient, not candidate selection."""
import numpy as np

GRADIENT_COST_KEYS = ("residual_fast_slow_contractions", "residual_operand_positions_with_repetition",
    "residual_contraction_scalar_multiplies", "parameter_gradient_contractions",
    "parameter_gradient_contraction_scalar_multiplies", "coefficient_products",
    "coefficient_product_scalar_multiplies", "gradient_points", "gradient_seconds")


def final_gradient(gradient, g, model, saved, last_a, cost):
    b, a, c = model["basis"], model["heads"], model["slow"]
    terms, total, product = gradient.gradients(g["z"], g["slow"], g["dz"], g["ds"], g["lf"], g["ls"],
        b, a, c, saved["data_residual_q"], saved["mesh_prediction_q"], cost)
    checks = {"coefficient_products": gradient.close(product, saved["coefficients"], "same_final_products"),
        "orthogonality": gradient.close(b.T @ b, np.eye(3), "final_basis_orthogonality", 2e-12)}
    horizontal = total["basis"] - b @ (b.T @ total["basis"])
    left, right = b.T @ total["basis"], np.einsum("pko,plo->kl", total["heads"], a)
    checks["gauge_identity"] = gradient.close(left, right, "final_gauge_identity")
    arrays = {"horizontal_basis_gradient": horizontal, "gauge_left": left, "gauge_right": right}
    if last_a is not None:
        observed = np.vstack((total["heads"].reshape(24, 4), total["slow"]))
        reference = 2 * last_a["stationarity"]
        checks["last_accepted_A_same_point"] = gradient.close(observed, reference, "same_point_A_stationarity")
        arrays["last_accepted_A_gradient_reference"] = reference
    norms = {}
    for key, components in terms.items():
        part_norms = [gradient.norm(value) for value in components]
        denominator = sum(value["frobenius"] for value in part_norms)
        norms[key] = {**gradient.norm(total[key]), "data_mesh_ridge": part_norms,
            "relative_cancellation_residual": gradient.norm(total[key])["frobenius"] / denominator if denominator else 0.0}
        for name, value in zip(("data", "mesh", "ridge"), components, strict=True):
            arrays[key + "__" + name] = value
        arrays[key + "__total"] = total[key]
    return {"norms": norms, "horizontal_basis_gradient": gradient.norm(horizontal), "checks": checks,
        "A_reference_point": None if last_a is None else last_a["tag"]}, arrays


def reference_comparisons(current, original):
    refs = {"K3": original["final"], **original["references"]}
    result = {}
    for name, reference in refs.items():
        result[name] = {"J_ratio": current["J"] / reference["J"],
            "data_ratio": current["data"] / reference["data"],
            "mesh_ratio": current["mesh"] / reference["mesh"] if reference["mesh"] else None,
            "ridge_ratio": current["ridge"] / reference["ridge"] if reference["ridge"] else None,
            "risk_per_family_ratio": (np.asarray(current["risk_per_family"]) / np.asarray(reference["risk_per_family"])).tolist(),
            "risk_per_view_family_ratio": (np.asarray(current["risk_per_view_family"]) / np.asarray(reference["risk_per_view_family"])).tolist()}
    return result


def rounds(steps, start_j):
    result = []
    current = start_j
    for cycle in range(4, 21):
        events = [event for event in steps if event["cycle"] == cycle]
        if not events:
            break
        end = events[-1]["accepted_objective"]["J"]
        result.append({"cycle": cycle, "blocks_observed": len(events), "before_J": current, "after_J": end,
            "relative_reduction": (current - end) / current, "both_blocks_completed": len(events) == 2,
            "both_accepted": len(events) == 2 and all(event["accepted"] for event in events)})
        current = end
    return result
