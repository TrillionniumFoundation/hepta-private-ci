"""Common training-only moment estimator; no C/S/D/E or generator import."""
from fractions import Fraction as F
import hashlib
import math

import numpy as np

Q = 1 << 24
DIRECTION = (1, 1, -1, -1)  # Common declared information, not fitted.
T_SHA256 = "a58c068e66cf84090d76a5d93feeb98ce97db4aa3bb7fd690bf37f7ea4430efe"
T_BYTES = 23126


def estimate_moments(words, labels, quantum=Q):
    """Exact sample-moment arithmetic; no population support guarantee."""
    words, labels = np.asarray(words), np.asarray(labels)
    if (words.ndim != 2 or words.shape[1] != 4 or words.dtype.kind not in "iu"
            or labels.shape != (len(words),) or labels.dtype.kind not in "iu"
            or np.any(words < -(1 << 31)) or np.any(words >= (1 << 31))
            or np.any(labels > 2) or np.any(labels < 0)
            or type(quantum) is not int or quantum < 2):
        raise ValueError("integer four-coordinate labeled observations required")
    count = [int(np.count_nonzero(labels == event)) for event in range(3)]
    if min(count) < 2:
        raise ValueError("each class needs at least two observations")
    means, scatter = [], [[F(0) for _ in range(4)] for _ in range(4)]
    residual_abs = [F(0) for _ in range(4)]
    for event in range(3):
        data = [tuple(map(int, row)) for row in words[labels == event]]
        total = [sum(row[j] for row in data) for j in range(4)]
        mean = [F(total[j], count[event] * quantum) for j in range(4)]
        means.append(mean)
        for j in range(4):
            residual_abs[j] += sum((abs(F(row[j], quantum) - mean[j]) for row in data), F(0))
            for k in range(4):
                cross = sum(row[j] * row[k] for row in data)  # Python integers.
                scatter[j][k] += (cross - F(total[j] * total[k], count[event])) / quantum ** 2
    degrees = len(words) - 3
    covariance = [[entry / degrees for entry in row] for row in scatter]
    along = sum((DIRECTION[j] * DIRECTION[k] * covariance[j][k]
                 for j in range(4) for k in range(4)), F(0)) / 4
    sensor_variance = (sum(covariance[j][j] for j in range(4)) - along) / 3
    nuisance_variance = (along - sensor_variance) / 4
    if sensor_variance <= 0 or nuisance_variance <= 0:
        raise ValueError("FIT_REJECTED: positive-width model unsupported; no epsilon or clipping")
    # Bound the effect of rounding on this same sample, not population uncertainty.
    radius = F(1, 2 * quantum)
    covariance_error = [[(2 * radius * (residual_abs[j] + residual_abs[k])
                         + 4 * len(words) * radius ** 2) / degrees
                        for k in range(4)] for j in range(4)]
    sensor_error = sum((abs(F(int(j == k)) - F(DIRECTION[j] * DIRECTION[k], 4))
                        * covariance_error[j][k] for j in range(4) for k in range(4)), F(0)) / 3
    nuisance_error = (sum((covariance_error[j][k] for j in range(4) for k in range(4)), F(0)) / 4
                      + sensor_error) / 4
    a, b = math.sqrt(float(3 * nuisance_variance)), math.sqrt(float(3 * sensor_variance))
    if not all(math.isfinite(x) and x > 0 for x in (a, b)):
        raise ValueError("FIT_REJECTED: nonrepresentable positive widths")
    return {
        "schema": "hepta.matched-training.parameters.v1", "examples": len(words),
        "class_counts": count, "pooled_degrees_of_freedom": degrees, "quantum": quantum,
        "means_exact": [[str(x) for x in row] for row in means],
        "covariance_exact": [[str(x) for x in row] for row in covariance],
        "sensor_variance_exact": str(sensor_variance), "nuisance_variance_exact": str(nuisance_variance),
        "sensor_half_width_hex": b.hex(), "nuisance_half_width_hex": a.hex(),
        "direction_declared": list(DIRECTION), "eta_declared": str(F(1, len(words) + 1)),
        "mixed_event_prior_declared": ["1/3"] * 3,
        "time_hypotheses_declared": [[noise, law] for noise in ("iid", "shared")
                                     for law in ("mixed", "hold_suffix")],
        "hypothesis_prior_declared": ["1/4"] * 4,
        "word_bits_declared": 32, "gaussian_nuisance_nodes_declared": 16,
        "quantization_sample_sensitivity": {
            "mean_absolute_bound": str(radius), "sensor_variance_absolute_bound": str(sensor_error),
            "nuisance_variance_absolute_bound": str(nuisance_error),
            "scope": "same finite sample rounding sensitivity, not population coverage",
        },
        "unidentified_by_T": ["deployment_event_frequencies", "temporal_mixture_weights",
                              "hold_suffix_frequency", "shift_amplitudes", "contamination_probability"],
        "estimation": "N-3 pooled covariance; plug-in moment model, not MLE or posterior over parameters",
    }


def fit_original_t(path):
    raw = path.read_bytes()
    if len(raw) != T_BYTES or hashlib.sha256(raw).hexdigest() != T_SHA256:
        raise ValueError("only frozen original T_data.npz is admitted")
    with np.load(path, allow_pickle=False) as archive:
        if set(archive.files) != {"obs_q24", "label"}:
            raise ValueError("original T array keys")
        words, labels = archive["obs_q24"], archive["label"]
    if words.shape != (1536, 4) or not np.array_equal(np.bincount(labels), [512] * 3):
        raise ValueError("original balanced T dimensions")
    fitted = estimate_moments(words, labels)
    fitted["training_artifact"] = {"sha256": T_SHA256, "bytes": T_BYTES, "seed": 920001}
    return fitted
