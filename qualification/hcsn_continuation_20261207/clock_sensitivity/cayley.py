"""Positive midpoint/Cayley candidate with explicit global rate admission."""
import functools
import math
from pathlib import Path
import sys

import numpy as np

from midpoint import drive_for, forward as run_steps
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hcsn_rollover_audit_20261206"))
from operators import reference, tridiagonal


def rate_admission(model):
    """Bound all state-dependent rates for every feedback drive in [-30, 30].

    B(z)+B(-z) <= 2+abs(z). Pe is affine in drive, so the largest absolute
    Pe on this entire interval occurs at an endpoint. Dropping the reflected
    top-edge upward rate can only reduce the exit rate. No rate is clipped.
    """
    if model.arm == "tanh":
        return {"exit_rate_bound": None, "substeps": 0, "minimum_stay_bound": None}
    if model.dtype != np.dtype(np.float64):
        raise TypeError("FP64 probability-law profile required")
    d, top, dx = reference.DIFFUSION, reference.TOP, float(model.geo["dx"])
    pe = (reference.REFERENCE - d/top*np.asarray([-30., 30.])[:, None]
          -model.geo["force"]) * dx/d
    raw_bound = d/(dx*dx) * (2 + float(abs(pe).max()))
    bound = np.nextafter(raw_bound * (1 + 64*np.finfo(float).eps), np.inf)
    substeps = max(1, math.ceil(.5 * model.dt * bound * (1 + 64*np.finfo(float).eps)))
    stay_bound = 1 - .5 * model.dt * bound / substeps
    if stay_bound < 0 or not np.isfinite(bound):
        raise ArithmeticError("global positivity admission failed")
    return {"exit_rate_bound": float(bound), "substeps": substeps,
            "minimum_stay_bound": float(stay_bound)}


def euler_active(active, up, down, duration):
    stay = 1 - duration*(up + down)
    if not np.isfinite(stay).all() or stay.min() < 0:
        raise ArithmeticError("actual rate violates positivity admission; no clipping performed")
    out = stay * active
    out[..., 1:] += duration*up[..., :-1]*active[..., :-1]
    out[..., :-1] += duration*down[..., 1:]*active[..., 1:]
    event = duration*down[..., 0]*active[..., 0]
    return out, event


def cayley_active(active, up, down, duration, substeps):
    """Positive Cayley factors on the full active/absorbing-event generator."""
    event = np.zeros(active.shape[:-1])
    half = duration/(2*substeps)
    for _ in range(substeps):
        rhs, first_event = euler_active(active, up, down, half)
        active = tridiagonal(up, down, rhs, half)
        event += first_event + half*down[..., 0]*active[..., 0]
    return active, event


@functools.lru_cache(maxsize=8)
def tanh_coefficients(dt):
    tau = np.geomspace(.05, 2, 28)
    result = (-np.expm1(-.5*dt/tau), -np.expm1(-dt/tau))
    for value in result:
        value.setflags(write=False)
    return result


def step(model, state, params, x):
    if state.dtype != np.float64 or model.dtype != np.dtype(np.float64):
        raise TypeError("FP64 state and model required")
    observation = (state @ model.features).reshape(len(state), -1)
    initial_drive = drive_for(model, params, x, observation)
    if model.arm == "tanh":
        half_alpha, alpha = tanh_coefficients(model.dt)
        proposal = np.tanh(initial_drive[..., None]/10*model.gain + model.threshold + .5*state)
        half = (1-half_alpha)*state + half_alpha*proposal
        drive = drive_for(model, params, x, (half @ model.features).reshape(len(state), -1))
        proposal = np.tanh(drive[..., None]/10*model.gain + model.threshold + .5*half)
        return (1-alpha)*state + alpha*proposal, {"tail_bound": 0., "stencil_terms": 0}
    admission = getattr(model, "_cayley_admission", None)
    if admission is None:
        admission = rate_admission(model)
    count = admission["substeps"]
    active, age = state[..., :26], state[..., 26:]
    release = age[..., 0, None]*model.geo["reset"]
    up, down = model.rates(initial_drive)
    if float((up+down).max()) > admission["exit_rate_bound"]:
        raise ArithmeticError("initial feedback rate escaped global bound")
    half, half_event = active.copy(), np.zeros(active.shape[:-1])
    for _ in range(count):
        half, event = euler_active(half, up, down, model.dt/(2*count))
        half_event += event
    half += .5*release
    refractory = age.sum(-1) - .5*age[..., 0] + half_event
    features = half @ model.features[:26] + refractory[..., None]*model.features[26]
    drive = drive_for(model, params, x, features.reshape(len(state), -1))
    up, down = model.rates(drive)
    if float((up+down).max()) > admission["exit_rate_bound"]:
        raise ArithmeticError("midpoint feedback rate escaped global bound")
    value, event = cayley_active(active+.5*release, up, down, model.dt, count)
    result = np.concatenate((value+.5*release, age[..., 1:], event[..., None]), axis=-1)
    return result, {"tail_bound": 0., "stencil_terms": 2*count}


def forward(model, params, x):
    admission = rate_admission(model)
    model._cayley_admission = admission
    run = run_steps(model, params, x, stepper=step)
    run["max_single_semigroup_tail_bound"] = None  # Cayley has time error, not a Poisson-tail bound.
    run["explicit_rhs_applications"] = run.pop("stencil_terms")
    run["tridiagonal_solves"] = admission["substeps"] * x.shape[1]
    run["positivity_admission"] = admission
    return run
