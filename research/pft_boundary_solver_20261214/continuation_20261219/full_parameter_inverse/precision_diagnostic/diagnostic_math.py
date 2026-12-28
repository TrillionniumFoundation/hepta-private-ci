"""Algebra separating execution-mode offsets from directional remainders."""

import numpy as np


def vector(value):
    value = np.asarray(value, dtype=np.float64)
    if value.shape != (2,) or not np.all(np.isfinite(value)):
        raise ValueError("two finite output coordinates required")
    return value


def mode_accounting(parent_grad, parent_inference, actual_grad, actual_inference, j_effective):
    pg, pi, ag, ai, ju = map(vector, (parent_grad, parent_inference, actual_grad,
                                     actual_inference, j_effective))
    baseline_offset = pi - pg
    endpoint_offset = ai - ag
    grad_remainder = ag - pg - ju
    inference_remainder = ai - pi - ju
    cross_mode_remainder = ai - pg - ju
    values = {"parent_inference_minus_grad": baseline_offset,
              "endpoint_inference_minus_grad": endpoint_offset,
              "change_in_mode_offset": endpoint_offset - baseline_offset,
              "same_grad_mode_remainder": grad_remainder,
              "same_inference_mode_remainder": inference_remainder,
              "cross_mode_remainder_using_current_grad_parent": cross_mode_remainder}
    identities = {"cross_minus_baseline_minus_same_inference":
                      cross_mode_remainder - baseline_offset - inference_remainder,
                  "remainder_difference_minus_mode_offset_change":
                      inference_remainder - grad_remainder - (endpoint_offset - baseline_offset)}
    return {"vectors": {key: value.tolist() for key, value in values.items()},
            "norms": {key: float(np.linalg.norm(value)) for key, value in values.items()},
            "identity_roundoff_norms": {key: float(np.linalg.norm(value)) for key, value in identities.items()},
            "curvature_bound_claim": False}


def signed_differences(parent, plus, minus, j_plus, j_minus, epsilon,
                       plus_norm_squared, minus_norm_squared):
    f0, fp, fm, jp, jm = map(vector, (parent, plus, minus, j_plus, j_minus))
    epsilon = float(epsilon)
    if not np.isfinite(epsilon) or epsilon <= 0:
        raise ValueError("positive finite registered epsilon required")
    central = (fp - fm) / (2 * epsilon)
    installed_linear_central = (jp - jm) / (2 * epsilon)
    # RN32(theta+h*v)-theta and RN32(theta-h*v)-theta need not be negatives.
    even_corrected = fp + fm - 2 * f0 - (jp + jm)
    norm_squared_sum = float(plus_norm_squared + minus_norm_squared)
    if not np.isfinite(norm_squared_sum) or norm_squared_sum < 0:
        raise ValueError("finite nonnegative installed norm required")
    values = {"central_observed_change_per_epsilon": central,
              "central_installed_J_change_per_epsilon": installed_linear_central,
              "central_observation_minus_installed_J": central - installed_linear_central,
              "even_remainder_after_installation_asymmetry_correction": even_corrected}
    return {"epsilon": epsilon, "vectors": {key: value.tolist() for key, value in values.items()},
            "norms": {key: float(np.linalg.norm(value)) for key, value in values.items()},
            "even_remainder_over_installed_squared_norm_sum":
                float(np.linalg.norm(even_corrected)) / norm_squared_sum if norm_squared_sum > 0 else None,
            "curvature_bound_claim": False}


def repeat_spread(values):
    rows = np.asarray(values, dtype=np.float64)
    if rows.ndim != 2 or rows.shape[1] != 2 or not len(rows) or not np.all(np.isfinite(rows)):
        raise ValueError("nonempty finite two-coordinate repeats required")
    differences = rows - rows[0]
    return {"baseline": rows[0].tolist(), "all_values": rows.tolist(),
            "differences_from_first": differences.tolist(),
            "maximum_difference_norm": float(np.max(np.linalg.norm(differences, axis=1))),
            "baseline_selection": "first predeclared observation, not a fitted correction"}
