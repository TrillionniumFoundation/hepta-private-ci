"""Blockwise full-parameter linear inverse and measured residual accounting."""

import hashlib

import numpy as np


def require(condition, message):
    if not condition:
        raise ValueError(message)


def array_sha(value):
    value = np.ascontiguousarray(value)
    digest = hashlib.sha256((str(value.dtype) + ":" + repr(value.shape) + "\n").encode())
    digest.update(value.tobytes())
    return digest.hexdigest()


def gram_from_blocks(blocks):
    require(bool(blocks), "empty full-parameter Jacobian")
    gram = np.zeros((2, 2), dtype=np.float64)
    records = []
    for name, block in blocks.items():
        require(block.dtype == np.dtype("float64") and block.shape[0] == 2,
                "Jacobian block must have two F64 output rows")
        require(bool(np.all(np.isfinite(block))), "nonfinite Jacobian block: " + name)
        flat = block.reshape(2, -1)
        aa, ab, bb = (float(np.dot(flat[i], flat[j])) for i, j in ((0, 0), (0, 1), (1, 1)))
        contribution = np.array([[aa, ab], [ab, bb]], dtype=np.float64)
        gram += contribution
        records.append({"name": name, "shape": list(block.shape[1:]),
                        "parameter_elements": int(flat.shape[1]), "jacobian_sha256": array_sha(block),
                        "gram_contribution": contribution.tolist(),
                        "nonzero_gradient_elements": [int(np.count_nonzero(row)) for row in flat]})
    require(bool(np.all(np.isfinite(gram))), "Gram accumulation overflow")
    return gram, records


def gram_admission(gram, rank_relative_tolerance, condition_limit):
    require(gram.shape == (2, 2) and np.array_equal(gram, gram.T), "Gram must be exactly symmetric 2x2")
    require(bool(np.all(np.isfinite(gram))), "nonfinite Gram")
    eigenvalues = np.linalg.eigvalsh(gram)
    largest, smallest = float(eigenvalues[-1]), float(eigenvalues[0])
    threshold = rank_relative_tolerance * max(0.0, largest)
    rank = int(np.count_nonzero(eigenvalues > threshold))
    raw_condition = largest / smallest if smallest > 0.0 else None
    condition = raw_condition if raw_condition is not None and np.isfinite(raw_condition) else None
    status = "admitted"
    if largest <= 0.0 or rank != 2:
        status = "numerical_rank_not_two"
    elif condition is None or condition > condition_limit:
        status = "condition_limit_exceeded"
    return {"admitted": status == "admitted", "status": status, "eigenvalues": eigenvalues.tolist(),
            "numerical_rank": rank, "rank_threshold": threshold, "condition_number": condition,
            "rank_relative_tolerance": rank_relative_tolerance, "condition_limit": condition_limit}


def method_coefficients(method, gram, requested, gram_decision):
    require(requested.shape == (2,) and bool(np.all(np.isfinite(requested))), "two finite requested increments required")
    if method == "inverse":
        if not gram_decision["admitted"]:
            return None, {"admitted": False, "status": gram_decision["status"]}
        coefficients = np.linalg.solve(gram, requested)
        require(bool(np.all(np.isfinite(coefficients))), "nonfinite right-inverse coefficients")
        return coefficients, {"admitted": True, "status": "admitted", "two_by_two_linear_solves": 1}
    require(method == "gradient_ray", "unregistered local method")
    kr = gram @ requested
    numerator, denominator = float(np.dot(requested, kr)), float(np.dot(kr, kr))
    finite = bool(np.isfinite(numerator) and np.isfinite(denominator))
    record = {"admitted": False, "status": "gradient_scale_denominator_zero_or_nonfinite",
              "scale_numerator": numerator if np.isfinite(numerator) else None,
              "scale_denominator": denominator if np.isfinite(denominator) else None,
              "two_by_two_linear_solves": 0}
    if not finite or denominator <= 0.0 or numerator < 0.0:
        return None, record
    scale = numerator / denominator
    coefficients = scale * requested
    if not np.isfinite(scale) or not np.all(np.isfinite(coefficients)):
        record["status"] = "gradient_scale_overflow"
        return None, record
    record.update(admitted=True, status="admitted", scale=scale)
    return coefficients, record


def target_admission(parent_log_probs, epsilon):
    require(parent_log_probs.shape == (2,) and bool(np.all(np.isfinite(parent_log_probs))),
            "parent observation must contain two finite log probabilities")
    target = parent_log_probs + float(epsilon)
    valid = bool(np.all(np.isfinite(target)) and np.all(target < 0.0))
    return target, {"admitted": valid, "status": "admitted" if valid else "target_log_probability_not_strictly_negative",
                    "epsilon": float(epsilon), "target": target.tolist()}


def block_direction(block, coefficients):
    require(coefficients.shape == (2,) and bool(np.all(np.isfinite(coefficients))), "invalid inverse coefficients")
    value = coefficients[0] * block[0] + coefficients[1] * block[1]
    require(bool(np.all(np.isfinite(value))), "nonfinite proposed parameter increment")
    return value


def installation_block(parent, delta, jacobian):
    require(parent.dtype == np.dtype("float32") and delta.dtype == np.dtype("float64"), "installation requires F32 parent and F64 increment")
    require(parent.shape == delta.shape and jacobian.shape == (2, *parent.shape), "installation block shape mismatch")
    with np.errstate(over="raise", invalid="raise"):
        installed = np.asarray(parent.astype(np.float64) + delta, dtype=np.float32)
        effective = installed.astype(np.float64) - parent.astype(np.float64)
        error = effective - delta
    require(bool(np.all(np.isfinite(installed))), "nonfinite installed parameter")
    flat = jacobian.reshape(2, -1)
    record = {"elements": int(parent.size),
              "changed_storage_words": int(np.count_nonzero(installed.view(np.uint32) != parent.view(np.uint32))),
              "changed_numeric_elements": int(np.count_nonzero(effective)),
              "ideal_norm_squared": float(np.dot(delta.ravel(), delta.ravel())),
              "effective_norm_squared": float(np.dot(effective.ravel(), effective.ravel())),
              "installation_error_norm_squared": float(np.dot(error.ravel(), error.ravel())),
              "maximum_installation_error": float(np.max(np.abs(error))) if error.size else 0.0,
              "ideal_linear_change": (flat @ delta.ravel()).tolist(),
              "effective_linear_change": (flat @ effective.ravel()).tolist(),
              "installation_linear_error": (flat @ error.ravel()).tolist(),
              "ideal_delta_sha256": array_sha(delta), "effective_delta_sha256": array_sha(effective),
              "installed_words_sha256": array_sha(installed)}
    return installed, record


def summarize_installation(records):
    scalar_sums = ("elements", "changed_storage_words", "changed_numeric_elements",
                   "ideal_norm_squared", "effective_norm_squared", "installation_error_norm_squared")
    report = {key: sum(item[key] for item in records) for key in scalar_sums}
    for key in ("ideal_linear_change", "effective_linear_change", "installation_linear_error"):
        report[key] = np.sum([item[key] for item in records], axis=0, dtype=np.float64).tolist()
    report["parameter_tensors"] = len(records)
    report["changed_parameter_tensors"] = sum(item["changed_storage_words"] > 0 for item in records)
    report["maximum_installation_error"] = max(item["maximum_installation_error"] for item in records)
    report["ideal_norm"] = float(np.sqrt(report["ideal_norm_squared"]))
    report["effective_norm"] = float(np.sqrt(report["effective_norm_squared"]))
    report["installation_error_norm"] = float(np.sqrt(report["installation_error_norm_squared"]))
    report["backbone_changed_storage_words"] = sum(item["changed_storage_words"] for item in records if item["name"] != "embed_out.weight")
    report["head_changed_storage_words"] = sum(item["changed_storage_words"] for item in records if item["name"] == "embed_out.weight")
    report["per_parameter"] = records
    return report


def residual_diagnostics(parent, actual, requested, installation):
    ideal_linear = np.asarray(installation["ideal_linear_change"], dtype=np.float64)
    effective_linear = np.asarray(installation["effective_linear_change"], dtype=np.float64)
    rounding_linear = np.asarray(installation["installation_linear_error"], dtype=np.float64)
    vectors = {"actual_change": actual - parent, "requested_change": requested,
               "linear_fit_error": ideal_linear - requested,
               "installation_linear_error": rounding_linear,
               "measured_remainder_after_effective_linear_prediction": actual - parent - effective_linear,
               "actual_target_residual": actual - parent - requested,
               "ideal_linear_prediction": parent + ideal_linear,
               "effective_linear_prediction": parent + effective_linear}
    require(all(value.shape == (2,) and np.all(np.isfinite(value)) for value in vectors.values()), "nonfinite or malformed residual diagnostic")
    decomposition = vectors["linear_fit_error"] + rounding_linear + vectors["measured_remainder_after_effective_linear_prediction"]
    result = {key: value.tolist() for key, value in vectors.items()}
    result["norms"] = {key: float(np.linalg.norm(value)) for key, value in vectors.items()
                       if key not in ("ideal_linear_prediction", "effective_linear_prediction")}
    result["decomposition_roundoff_norm"] = float(np.linalg.norm(vectors["actual_target_residual"] - decomposition))
    norm2 = installation["effective_norm_squared"]
    result["measured_remainder_over_effective_norm_squared"] = result["norms"]["measured_remainder_after_effective_linear_prediction"] / norm2 if norm2 > 0.0 else None
    result["uniform_hessian_or_jacobian_error_bound_claim"] = False
    return result
