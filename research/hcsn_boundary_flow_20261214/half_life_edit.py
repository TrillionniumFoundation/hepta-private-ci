"""Direct edit of two clamped mode half-lives, without an optimizer.

For the exact calibrated causal network, eta and receiver_ratio do not affect
the unique constant-input equilibrium. This module returns a new parameter
vector; it does not promise preservation of transient or periodic behavior.
"""

import math

import numpy as np


LOG_TWO = math.log(2.0)


def validate_parameters(theta):
    theta = np.asarray(theta)
    if theta.shape != (4,) or theta.dtype != np.float64 or not np.all(np.isfinite(theta)):
        raise ValueError("four finite float64 parameters required")
    gain, eta, amplitude, ratio = theta
    if (abs(gain) > .5 or not .3 <= eta <= 1.2
            or not .0003 <= amplitude <= .00049 or not .5 <= ratio <= 3.0):
        raise ValueError("parameters outside the clean causal-network box")
    return theta


def edit_half_lives(theta, tau_z, tau_w):
    """Set two local clamped half-lives and preserve k,e exactly.

    eta_new = log(2)/tau_z; ratio_new = tau_z/tau_w.
    Invalid targets are rejected, not clipped to a different requested target.
    Mathematical identities use real arithmetic; the returned values use
    binary64 and callers can inspect their realized half-life residuals.
    """
    theta = validate_parameters(theta)
    if (not np.isscalar(tau_z) or not np.isscalar(tau_w)
            or isinstance(tau_z, (bool, np.bool_)) or isinstance(tau_w, (bool, np.bool_))):
        raise ValueError("scalar real half-lives required")
    tau_z, tau_w = float(tau_z), float(tau_w)
    if not math.isfinite(tau_z) or not math.isfinite(tau_w) or tau_z <= 0 or tau_w <= 0:
        raise ValueError("finite strictly positive half-lives required")
    edited = theta.copy()
    edited[1] = LOG_TWO / tau_z
    edited[3] = tau_z / tau_w
    validate_parameters(edited)
    return edited


def realized_half_lives(theta):
    theta = validate_parameters(theta)
    return LOG_TWO / theta[1], LOG_TWO / (theta[1] * theta[3])
