"""Finite-precision attribution identities; no model, derivative, or optimizer."""

import hashlib
import numpy as np

from inverse_math import array_sha, block_direction, require


def word_comparison(actual, expected):
    actual, expected = np.ascontiguousarray(actual), np.ascontiguousarray(expected)
    require(actual.dtype == expected.dtype and actual.shape == expected.shape, "word comparison schema differs")
    require(actual.dtype.itemsize in (1, 2, 4, 8), "unsupported word size")
    view = np.dtype("u" + str(actual.dtype.itemsize))
    unequal = int(np.count_nonzero(actual.view(view) != expected.view(view)))
    return {"dtype": str(actual.dtype), "shape": list(actual.shape), "elements": int(actual.size),
            "array_bytes": int(actual.nbytes), "expected_array_sha256": array_sha(expected),
            "actual_array_sha256": array_sha(actual), "unequal_storage_words": unequal,
            "exact_word_readback_verified": unequal == 0}


def state_sha_from_entries(entries):
    digest = hashlib.sha256()
    for kind in ("parameter", "buffer"):
        for name, item in sorted(entries[kind].items()):
            digest.update((kind + ":" + name + "\0" + item + "\n").encode())
    return digest.hexdigest()


def branch_arrays(parent, block, coefficients):
    require(parent.dtype == np.dtype("float32"), "original parent must be F32")
    require(block.dtype == np.dtype("float64") and block.shape == (2, *parent.shape), "original J schema differs")
    delta = block_direction(block, coefficients)
    with np.errstate(over="raise", invalid="raise"):
        ideal = parent.astype(np.float64) + delta
        rounded = ideal.astype(np.float32)
        lifted = rounded.astype(np.float64)
    require(all(np.isfinite(x).all() for x in (delta, ideal, rounded, lifted)), "nonfinite installation")
    return ideal, rounded, lifted, {
        "ideal_delta_sha256": array_sha(delta),
        "historical_F32_words_sha256": array_sha(rounded),
        "ideal_F64_words_sha256": array_sha(ideal),
        "lifted_F32_words_sha256": array_sha(lifted),
        "ideal_and_lifted_unequal_words": word_comparison(ideal, lifted)["unequal_storage_words"],
        "maximum_absolute_weight_rounding_difference": float(np.max(np.abs(lifted - ideal))) if ideal.size else 0.0,
        "nominal_linear_change": (block.reshape(2, -1) @ delta.ravel()).tolist()}


def attribution_vectors(historical_f32, promoted_rounded, promoted_ideal, target,
                        historical_parent, promoted_parent, nominal_linear_change):
    arrays = [np.asarray(v, dtype=np.float64) for v in
        (historical_f32, promoted_rounded, promoted_ideal, target,
         historical_parent, promoted_parent, nominal_linear_change)]
    require(all(v.shape == (2,) and np.isfinite(v).all() for v in arrays), "two finite observations required")
    old, rounded, ideal, target, old_parent, new_parent, linear = arrays
    vectors = {
        "historical_F32_target_residual": old - target,
        "promoted_ideal_target_residual": ideal - target,
        "weight_rounding_effect_under_promoted_path": rounded - ideal,
        "historical_F32_minus_promoted_rounded_path": old - rounded,
        "parent_historical_F32_minus_promoted_path": old_parent - new_parent,
        "historical_F32_change_minus_old_J_prediction": old - old_parent - linear,
        "promoted_ideal_change_minus_old_J_prediction": ideal - new_parent - linear,
        "parent_centered_historical_minus_promoted_path":
            (old - rounded) - (old_parent - new_parent)}
    direct_sum = (vectors["promoted_ideal_target_residual"]
        + vectors["weight_rounding_effect_under_promoted_path"]
        + vectors["historical_F32_minus_promoted_rounded_path"])
    centered_sum = (vectors["promoted_ideal_change_minus_old_J_prediction"]
        + vectors["weight_rounding_effect_under_promoted_path"]
        + vectors["parent_centered_historical_minus_promoted_path"])
    return {"vectors": {name: value.tolist() for name, value in vectors.items()},
        "norms": {name: float(np.linalg.norm(value)) for name, value in vectors.items()},
        "identity_roundoff_norms": {
            "target_residual": float(np.linalg.norm(vectors["historical_F32_target_residual"] - direct_sum)),
            "parent_centered": float(np.linalg.norm(
                vectors["historical_F32_change_minus_old_J_prediction"] - centered_sum))},
        "causal_scope": "A-B changes installed parameter values under one fixed promoted path; "
            "the historical-F32 versus A comparison also spans execution time and numerical path",
        "all_F64_forward_claim": False, "pure_Taylor_curvature_claim": False,
        "uniform_derivative_or_Hessian_bound_claim": False}


def output_difference(current, historical):
    current, historical = np.asarray(current), np.asarray(historical)
    require(current.shape == historical.shape and np.isfinite(current).all()
            and np.isfinite(historical).all(), "output schemas or finiteness differ")
    delta = current.astype(np.float64) - historical.astype(np.float64)
    return {"shape": list(current.shape), "current_dtype": str(current.dtype),
            "historical_dtype": str(historical.dtype),
            "numeric_elements_different": int(np.count_nonzero(delta)),
            "maximum_absolute_difference": float(np.max(np.abs(delta))) if delta.size else 0.0,
            "frobenius_difference": float(np.linalg.norm(delta)),
            "same_dtype_exact_words": bool(current.dtype == historical.dtype
                and current.tobytes() == historical.tobytes())}

