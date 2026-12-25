"""Checked ten-token inverse CDF shared by current confirmation execution.

Intervals are left closed and right open. F64 normalization roundoff is
accepted without renormalization; a terminal rounding gap belongs to the last
positive-probability token. This matches the native HCSNO001 sampler.
"""
import numpy as np


def sample_tokens(probabilities, unit_uniforms):
    probability = np.asarray(probabilities)
    uniforms = np.asarray(unit_uniforms)
    if probability.dtype.kind not in "fiu" or uniforms.dtype.kind not in "fiu":
        raise ValueError("real numeric probabilities and uniform variates required")
    probability = probability.astype(np.float64, copy=False)
    uniforms = uniforms.astype(np.float64, copy=False)
    if (probability.ndim != 2 or probability.shape[1] != 10 or len(probability) == 0
            or uniforms.shape != (len(probability),)
            or not np.isfinite(probability).all() or np.any(probability < 0)
            or np.any(probability > 1) or not np.isfinite(uniforms).all()
            or np.any(uniforms < 0) or np.any(uniforms >= 1)):
        raise ValueError("normalized ten-token laws and U[0,1) variates required")
    cumulative = np.cumsum(probability, axis=1, dtype=np.float64)
    if np.any(np.abs(cumulative[:, -1]-1) > 16*np.finfo(np.float64).eps):
        raise ValueError("token probability mass differs from one")
    indices = np.sum(uniforms[:, None] >= cumulative, axis=1)
    last_positive = 9-np.argmax(probability[:, ::-1] > 0, axis=1)
    return np.minimum(indices, last_positive).astype(np.int64)
