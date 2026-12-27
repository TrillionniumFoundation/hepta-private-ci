"""Literal _ce/_context/_step_record fragments of the published native objective.

Only imports and this module header are new. Fragment provenance is in
SOURCE_PINS.json. No driver, C0 solver or legacy work() is reimplemented here.
"""
from dataclasses import fields
import numpy as np
from natural400_common import owned
ETA = 4.0

def _ce(log_mass, values):
    """Finite supported entries only: forced Emit never divides by zero."""
    if (log_mass.shape != values.shape or log_mass.ndim != 2
            or np.isnan(log_mass).any() or np.isposinf(log_mass).any()
            or not np.isfinite(values).all()):
        raise ValueError("Finite values and valid supported log masses")
    if not np.isfinite(log_mass).any(axis=1).all():
        raise ValueError("At least one supported action/context")
    terms = log_mass - ETA * values
    maximum = terms.max(axis=1, keepdims=True)
    shifted = np.exp(terms - maximum)
    denominator = shifted.sum(axis=1, keepdims=True)
    posterior = shifted / denominator
    value = -(maximum[:, 0] + np.log(denominator[:, 0])) / ETA
    if not np.isfinite(value).all() or not np.isfinite(posterior).all():
        raise FloatingPointError("Unrepresentable CE")
    if np.any(np.isfinite(log_mass) & (posterior <= 0)):
        raise FloatingPointError("Positive CE support underflowed")
    return owned(value), owned(posterior)

def _context(values):
    n = len(values)
    root, posterior = _ce(np.full((1, n), -np.log(n), dtype="<f8"), values[None, :])
    return float(root[0]), owned(posterior[0])

def _step_record(step):
    return {"full_state_words": step.full_state_words, "features": step.features,
            "current_fees": step.current_fees, "values": step.values,
            "profile": step.profile, "layout": step.layout,
            "scalar_steps": tuple({f.name: getattr(s, f.name) for f in fields(s)}
                                  for s in step.steps)}
