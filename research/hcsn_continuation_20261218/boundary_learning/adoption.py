"""Adoption guard around the unchanged, frozen boundary-prefix estimator.

The supplied profile and parameter budgets must have a matching invariant-box
proof. This module checks the proof's state/parameter premises; it does not
prove invariance for an arbitrary caller-supplied profile. It never clips.
"""
import numpy as np

from identify import infer_prefix_state


class AdoptionError(ValueError):
    """The proposed parameters or inferred state fail an adoption premise."""


def validate_parameters(profile, weights, gains, guard):
    weights = np.asarray(weights, dtype=float)
    gains = np.asarray(gains, dtype=float)
    if weights.shape != (profile.n, profile.n) or gains.shape != (profile.n,):
        raise AdoptionError("parameter shape mismatch")
    if not np.all(np.isfinite(weights)) or not np.all(np.isfinite(gains)):
        raise AdoptionError("nonfinite parameters")
    if np.any(np.diag(weights) != 0):
        raise AdoptionError("self-connections are fixed to zero")
    if np.any(gains <= guard["gain_min"]) or np.any(gains > guard["gain_max"]):
        raise AdoptionError("gain outside the proved adoption budget")
    if np.any(np.sum(np.abs(weights), axis=1) > guard["row_l1_max"]):
        raise AdoptionError("connection row outside the proved adoption budget")


def validate_prefix_state(profile, result, weights, gains, guard):
    """Reject a result outside the full invariant box, including cropped h0."""
    validate_parameters(profile, weights, gains, guard)
    state = np.asarray(result["state"], dtype=float)
    h0 = np.asarray(result["h0"], dtype=float)
    gains = np.asarray(gains, dtype=float)
    if state.shape != (3 * profile.n,) or h0.shape != (profile.n,):
        raise AdoptionError("inferred-state shape mismatch")
    if not np.all(np.isfinite(state)) or not np.all(np.isfinite(h0)):
        raise AdoptionError("nonfinite inferred state")
    x, h, z = state.reshape(profile.n, 3).T
    width = profile.settings["guard_width"]
    if np.any(x < profile.low + width) or np.any(x > profile.high - width):
        raise AdoptionError("margin outside the proved invariant box")
    if np.any(h < 0) or np.any(h > gains):
        raise AdoptionError("inferred recovery outside [0, gain]")
    if np.any(h0 < 0) or np.any(h0 > gains):
        raise AdoptionError("cropped initial recovery outside [0, gain]")
    if np.any(np.abs(z) > 2):
        raise AdoptionError("adaptation outside the proved invariant box")
    start = float(result["start_time"])
    available = float(result["data_available_until"])
    if not np.isfinite(start) or not np.isfinite(available) or start > available:
        raise AdoptionError("inconsistent prefix timing")
    return result


def infer_admissible_prefix(
    profile, observation, weights, gains, chart, filter_settings, guard
):
    """Infer from observed boundaries and reject inadmissible inferred states."""
    validate_parameters(profile, weights, gains, guard)
    result = infer_prefix_state(
        profile, observation, weights, gains, chart, filter_settings
    )
    return validate_prefix_state(profile, result, weights, gains, guard)
