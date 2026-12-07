"""Positive symmetric release and midpoint-feedback finite-law integrator.

This is a different numerical profile: frozen FP32 constants are promoted and
all internal arithmetic is FP64. It does not change the recurrent parameters.
"""
import numpy as np
from scipy.special import gammainc


def uniformized_active(model, active, drive, dt, tolerance=1e-15):
    """Approximate the absorbing CTMC semigroup by a positive Poisson mixture.

    Remaining tail mass is assigned to the last iterate, preserving mass.
    The ideal-arithmetic L1 error is at most 2*tail*input_mass; floating-point
    operation error is additional. No clipping or posterior normalization.
    """
    if active.dtype != np.float64 or drive.dtype != np.float64:
        raise TypeError("declared FP64 internal profile required")
    if not 0 < tolerance < 1 or dt <= 0:
        raise ValueError("positive duration and tail tolerance required")
    up, down = model.rates(drive)
    rate = (up + down).max(-1)
    mu = dt * rate
    terms = 1
    while float(gammainc(terms + 1, mu).max()) > tolerance:
        terms += 1
        if terms > 10000:
            raise ArithmeticError("uniformization term budget exceeded")
    stay = 1 - (up + down) / rate[..., None]
    upward, downward = up / rate[..., None], down / rate[..., None]
    p, event = active.copy(), np.zeros(active.shape[:-1])
    weight = np.exp(-mu)
    result, absorbed = weight[..., None] * p, weight * event
    for k in range(1, terms + 1):
        next_p = stay * p
        next_p[..., 1:] += upward[..., :-1] * p[..., :-1]
        next_p[..., :-1] += downward[..., 1:] * p[..., 1:]
        event = event + downward[..., 0] * p[..., 0]
        p = next_p
        weight = weight * mu / k
        mixture = gammainc(terms, mu) if k == terms else weight
        result += mixture[..., None] * p
        absorbed += mixture * event
    tail_bound = 2 * gammainc(terms + 1, mu) * active.sum(-1)
    return result, absorbed, float(tail_bound.max()), terms


def drive_for(model, params, x, features):
    raw = x @ params["input"].T + params["bias"] + features @ params["recurrent"].T
    return 30 * np.tanh(raw / 30)


def symmetric_step(model, state, params, x):
    """Use a half-time predictor; retain the same physical refractory duration."""
    if state.dtype != np.float64 or model.dtype != np.dtype(np.float64):
        raise TypeError("FP64 state/model required")
    observation = (state @ model.features).reshape(len(state), -1)
    initial_drive = drive_for(model, params, x, observation)
    if model.arm == "tanh":
        tau = np.geomspace(.05, 2, 28)
        half_alpha, alpha = -np.expm1(-.5 * model.dt / tau), -np.expm1(-model.dt / tau)
        proposal = np.tanh(initial_drive[..., None]/10 * model.gain + model.threshold + .5 * state)
        half = (1 - half_alpha) * state + half_alpha * proposal
        middle_drive = drive_for(model, params, x, (half @ model.features).reshape(len(state), -1))
        middle = np.tanh(middle_drive[..., None]/10 * model.gain + model.threshold + .5 * half)
        return (1 - alpha) * state + alpha * middle, {"tail_bound": 0., "stencil_terms": 0}
    active, age = state[..., :26], state[..., 26:]
    release = age[..., 0, None] * model.geo["reset"]
    # At half time, half the first age bin has been released. Only the total
    # refractory mass is needed by the observation; every age row is identical.
    half_active, half_event, bound1, terms1 = uniformized_active(
        model, active + .25 * release, initial_drive, .5 * model.dt)
    half_active += .25 * release
    half_refractory = age.sum(-1) - .5 * age[..., 0] + half_event
    half_features = (half_active @ model.features[:26]
                     + half_refractory[..., None] * model.features[26])
    middle_drive = drive_for(model, params, x, half_features.reshape(len(state), -1))
    new_active, event, bound2, terms2 = uniformized_active(
        model, active + .5 * release, middle_drive, model.dt)
    new_active += .5 * release
    new_state = np.concatenate((new_active, age[..., 1:], event[..., None]), axis=-1)
    return new_state, {"tail_bound": max(bound1, bound2), "stencil_terms": terms1 + terms2}


def forward(model, params, x, stepper=symmetric_step):
    if x.dtype != np.float64 or any(v.dtype != np.float64 for v in params.values()):
        raise TypeError("FP64 input and promoted parameters required")
    state, mass_error, minimum, tail, terms = model.initial(len(x)), 0., 0., 0., 0
    for j in range(x.shape[1]):
        state, diagnostics = stepper(model, state, params, x[:, j])
        tail = max(tail, diagnostics["tail_bound"])
        terms += diagnostics["stencil_terms"]
        if model.arm != "tanh":
            mass_error = max(mass_error, float(abs(state.sum(-1)-1).max()))
            minimum = min(minimum, float(state.min()))
    if not np.isfinite(state).all() or mass_error > 1e-10 or minimum < -1e-14:
        raise ArithmeticError("invalid finite trajectory")
    return {"features": (state @ model.features).reshape(len(x), -1), "final_state": state,
            "mass_error": mass_error, "minimum_state": minimum,
            "max_single_semigroup_tail_bound": tail, "stencil_terms": terms}
