"""Closed-form residual fitting subject to exact normal-output preservation.

Rows are samples. A caller must use calibration tensors only. No fit or rank
decision uses validation or sealed labels. The result is a parameter increment,
not a replacement predictor.
"""

import numpy as np


def solve_nullspace(target_features, target_delta, normal_features, rtol=None):
    """Solve min ||A D - B|| subject to C D = 0 with an SVD null basis.

    The minimum-norm solution is Z @ lstsq(A @ Z, B), where columns of Z span
    ker(C). An unachievable target remains a nonzero reported residual. This
    function does not decide scientific acceptance thresholds.
    """
    a = np.asarray(target_features, dtype=np.float64)
    b = np.asarray(target_delta, dtype=np.float64)
    c = np.asarray(normal_features, dtype=np.float64)
    vector = b.ndim == 1
    if vector:
        b = b[:, None]
    if a.ndim != 2 or b.ndim != 2 or c.ndim != 2:
        raise ValueError("features and residuals must be matrices or a residual vector")
    if a.shape[0] != b.shape[0] or a.shape[1] != c.shape[1]:
        raise ValueError("feature and residual dimensions do not agree")
    if not all(np.isfinite(x).all() for x in (a, b, c)):
        raise ValueError("nonfinite calibration features or targets")
    if rtol is not None and rtol < 0:
        raise ValueError("rtol must be nonnegative")
    p = a.shape[1]
    if c.shape[0]:
        _, s, vh = np.linalg.svd(c, full_matrices=True)
        relative = np.finfo(np.float64).eps * max(c.shape) if rtol is None else rtol
        cutoff = relative * (s[0] if len(s) else 0.0)
        rank = int(np.sum(s > cutoff))
        z = vh[rank:].T
    else:
        rank = 0
        z = np.eye(p)
    if z.shape[1]:
        coefficients = np.linalg.lstsq(a @ z, b, rcond=rtol)[0]
        delta = z @ coefficients
    else:
        delta = np.zeros((p, b.shape[1]), dtype=np.float64)
    normal_residual = c @ delta
    residual = a @ delta - b
    return {
        "delta": delta[:, 0] if vector else delta,
        "normal_rank": rank,
        "nullity": int(z.shape[1]),
        "target_residual_l2": float(np.linalg.norm(residual)),
        "normal_residual_max_abs": float(np.max(np.abs(normal_residual), initial=0.0)),
        "target_fit": a @ delta,
    }


def repair_score(target_improvement, normal_degradation, target_threshold,
                 normal_tolerance, baseline_error, repaired_error, upper_error):
    """User-provided inclusive gates and an unclipped error-closure ratio.

    Degradation and improvement are already expressed in the task's locked
    metric direction. A failed retention gate gives zero for both metrics.
    Bounds and an upper reference are never inferred or substituted here.
    """
    values = [target_improvement, normal_degradation, target_threshold,
              normal_tolerance, baseline_error, repaired_error, upper_error]
    if not np.isfinite(values).all():
        raise ValueError("score requires finite measured values and confirmed thresholds")
    if normal_tolerance < 0 or target_threshold < 0:
        raise ValueError("tolerance and improvement threshold must be nonnegative")
    denominator = baseline_error - upper_error
    if denominator <= 0:
        raise ValueError("gradient reference must improve the baseline for error closure")
    retention = normal_degradation <= normal_tolerance
    return {
        "retention_pass": bool(retention),
        "dual_gate_pass": bool(retention and target_improvement >= target_threshold),
        "continuous_recovery": float((baseline_error - repaired_error) / denominator)
        if retention else 0.0,
    }

def solve_and_write(parameter, target_features, target_delta, normal_features, *,
                    index=None, transpose=False, additive=True):
    """Solve and write one audited readout or tensor slice with parameters frozen."""
    import torch

    result = solve_nullspace(target_features, target_delta, normal_features)
    delta = torch.as_tensor(result["delta"], dtype=parameter.dtype, device=parameter.device)
    if transpose:
        delta = delta.T
    target = parameter if index is None else parameter[index]
    if delta.numel() != target.numel():
        raise ValueError("closed-form update does not match the selected parameter shape")
    delta = delta.reshape(target.shape)
    if _assignment_observer is None:
        with torch.no_grad():
            values = target + delta if additive else delta
            if index is None:
                parameter.copy_(values)
            else:
                parameter[index] = values
    else:
        _assignment_observer(parameter, index, delta, additive, result)
    return result


_assignment_observer = None

