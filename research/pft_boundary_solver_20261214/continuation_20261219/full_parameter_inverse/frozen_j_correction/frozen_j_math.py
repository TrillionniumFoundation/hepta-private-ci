"""Fixed two-coordinate section rules; no adaptive tolerances or Jacobian changes."""
import numpy as np


def require(condition, message):
    if not condition:
        raise ValueError(message)


def safe_vector(value):
    return [float(x) if np.isfinite(x) else None for x in np.asarray(value).ravel()]


def section_guard(z, initial_norm, factor):
    z = np.asarray(z, dtype=np.float64)
    require(z.shape == (2,), "two section coefficients required")
    with np.errstate(over="ignore", invalid="ignore"):
        norm = float(np.linalg.norm(z))
    finite = bool(np.isfinite(z).all() and np.isfinite(norm))
    limit = float(factor * initial_norm)
    require(np.isfinite(limit) and limit > 0, "finite positive registered section limit required")
    return {"admitted": finite and norm <= limit, "section_z": safe_vector(z),
            "section_norm": norm if finite else None, "maximum_section_norm": limit,
            "finite": finite, "reason": "admitted" if finite and norm <= limit else
            "section_norm_exceeded" if finite else "nonfinite_section_coefficients"}


def inverse_coefficients(gram, z):
    require(gram.shape == (2, 2) and np.isfinite(gram).all(), "finite original Gram required")
    require(z.shape == (2,) and np.isfinite(z).all(), "finite section coefficients required")
    value = np.linalg.solve(gram, z)
    require(np.isfinite(value).all(), "nonfinite original-Gram solve")
    return value


def observed_residual(target, actual, threshold):
    actual = np.asarray(actual, dtype=np.float64)
    require(actual.shape == (2,) and np.isfinite(actual).all(), "two finite model observations required")
    residual = target - actual
    with np.errstate(over="ignore", invalid="ignore"):
        norm = float(np.linalg.norm(residual))
    require(np.isfinite(residual).all() and np.isfinite(norm), "nonfinite target residual")
    return residual, {"actual_log_probs": actual.tolist(), "target_minus_actual": residual.tolist(),
                     "residual_l2": norm, "satisfies_fixed_threshold": norm <= threshold,
                     "threshold": float(threshold), "arithmetic": "F64(target - actual)"}

