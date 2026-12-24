"""Saved values only: readout arithmetic, effective coordinates and comparisons."""
import math

import numpy as np

from audit_direct_common import prediction_arrays

INDICES = np.array([[24+u, 48+u, 52+4*u, 53+4*u, 54+4*u, 55+4*u,
                     36+2*u, 37+2*u] for u in range(4)])
MUTABLE = set(INDICES.ravel().tolist())
FROZEN = np.array([i for i in range(166) if i not in MUTABLE])
TAUS = [-1.0, -.5, -.25, -.125, 1.0, .5, .25, .125]
GAIN_MIN = 1e-8


def bits(values):
    return np.asarray(values, dtype="<f8").view("<u8")


def ordered_float_bits(value):
    raw = int(bits(value))
    return ((~raw) & ((1 << 64)-1)) if raw >> 63 else raw | (1 << 63)


def softplus(raw):
    return max(raw, 0.0) + math.log1p(math.exp(-abs(raw)))


def serial_sum(values):
    total = 0.0
    for value in values:
        total += float(value)
    return total


def effective(parameters):
    result = np.asarray(parameters[INDICES], dtype=float).copy()
    for u in range(4):
        for j in (6, 7):
            result[u, j] = softplus(float(result[u, j]))
    return result


def shaped(value, shape):
    result = np.asarray(value, dtype=float)
    if result.shape != shape or not np.isfinite(result).all():
        raise ValueError(f"expected finite {shape}, received {result.shape}")
    return result


def frozen(audit, name, anchor, actual):
    return audit.check(name+":frozen134_bits", np.array_equal(bits(anchor[FROZEN]), bits(actual[FROZEN])))


def requested(current, direction, tau):
    result = current.copy()
    for u in range(4):
        for j in range(8):
            if tau != 0.0 and direction[u, j] != 0.0:
                result[u, j] = float(current[u, j]) + tau*float(direction[u, j])
    return result


def installation(audit, name, previous, target, actual, prior):
    """Exact support/unchanged/linear bits; libm gain encoding gets numeric bounds."""
    observed = effective(actual)
    audit.close(name+":prior_effective", prior, effective(previous), atol=2e-14, rtol=2e-14)
    frozen(audit, name, previous, actual)
    audit.check(name+":requested_gain_domain", np.all(target[:, 6:] >= GAIN_MIN))
    audit.check(name+":installed_gain_domain", np.all(observed[:, 6:] >= GAIN_MIN))
    expected = previous.copy()
    unchanged, linear = [], []
    for u in range(4):
        for j in range(8):
            raw_index = int(INDICES[u, j])
            if bits(target[u, j]) == bits(prior[u, j]):
                unchanged.append(raw_index)
            elif j < 6:
                expected[raw_index] = target[u, j]
                linear.append(raw_index)
            else:
                gain = float(target[u, j])
                expected[raw_index] = gain + math.log(-math.expm1(-gain))
    audit.check(name+":unchanged_coordinate_bits", np.array_equal(bits(previous[unchanged]), bits(actual[unchanged])))
    audit.check(name+":linear_coordinate_bits", np.array_equal(bits(expected[linear]), bits(actual[linear])))
    audit.close(name+":inverse_encoding", actual, expected, atol=2e-13, rtol=2e-14)
    audit.close(name+":realized_effective", observed, target, atol=2e-14, rtol=2e-14)
    gains = INDICES[:, 6:].ravel()
    distances = [abs(ordered_float_bits(actual[i])-ordered_float_bits(expected[i])) for i in gains]
    return {"maximum_gain_raw_ulp_difference": max(distances, default=0),
            "all_inverse_raw_bits_equal": bool(np.array_equal(bits(actual), bits(expected))),
            "maximum_effective_installation_error": float(np.max(np.abs(observed-target))),
            "scope": "Selected saved arrays are checked bitwise separately; cross-libm inverse encodings have numeric bounds"}


def check_metric(audit, name, recorded, actual):
    audit.close(name+":mean_ce", recorded["mean_ce"], actual["mean_ce"], atol=2e-12, rtol=2e-12)
    for key in ("correct", "examples"):
        audit.check(name+":"+key, recorded[key] == actual[key])
    audit.close(name+":mass_extremum", recorded["maximum_mass_error"], actual["maximum_mass_error"], atol=1e-30, rtol=0)


def predictions(audit, path, parameters, expected_samples, source_labels):
    rows = audit.csv(path)
    samples, labels, features, logits, losses = prediction_arrays(rows)
    prefix = str(path.relative_to(audit.execution))
    audit.check(prefix+":sample_order", np.array_equal(samples, expected_samples))
    audit.check(prefix+":labels", np.array_equal(labels, source_labels[samples]))
    if not rows or not (np.isfinite(features).all() and np.isfinite(logits).all() and np.isfinite(losses).all()):
        raise ValueError("empty or nonfinite prediction values: " + prefix)
    head = audit.head(features, parameters[76:156].reshape(8, 10), parameters[156:166])
    audit.close(prefix+":frozen_head_readout", logits, head, atol=2e-12, rtol=2e-12)
    recomputed_ce = audit.ce(logits, labels)
    audit.close(prefix+":row_ce", losses, recomputed_ce, atol=2e-12, rtol=2e-12)
    prediction = np.argmax(logits, axis=1)
    audit.check(prefix+":argmax", np.array_equal(prediction, [int(r["prediction"]) for r in rows]))
    mass = np.array([float(r["maximum_mass_error"]) for r in rows])
    minimum = np.array([float(r["minimum_probability"]) for r in rows])
    audit.check(prefix+":finite_law_diagnostics", np.isfinite(mass).all() and np.isfinite(minimum).all())
    audit.check(prefix+":saved_law_limits", np.all((mass >= 0) & (mass <= 1e-10)) and np.all(minimum >= -1e-14))
    metric = {"mean_ce": serial_sum(losses)/len(rows),
              "independent_mean_ce": serial_sum(recomputed_ce)/len(rows),
              "correct": int(np.sum(prediction == labels)), "examples": len(rows),
              "maximum_mass_error": float(np.max(mass))}
    if not hasattr(audit, "comparison_prediction_paths"):
        audit.comparison_prediction_paths = set()
    audit.comparison_prediction_paths.add(str(path.resolve()))
    return {"metric": metric, "samples": samples, "labels": labels,
            "prediction": prediction, "ce": losses, "logits": logits}
