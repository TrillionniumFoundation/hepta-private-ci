"""Differentiate the actual fixed-substep map, including its kinetic parameter."""
from enum import Enum

import numpy as np

from kinetic_clock import Backend
from recurrent_trace import observation, paired_rate_function, propagate, rate_tangent


class CreditAxis(Enum):
    SELF_RECURRENCE = "self_recurrence"
    CROSS_RECURRENCE = "cross_recurrence"
    LOG_RATE = "conditional_post_cut_log_rate"


def drive(params, x, value, tangent, direction, backend):
    raw = x @ params["input"].T + params["bias"] + value @ params["recurrent"].T
    derivative = value @ direction.T + tangent @ params["recurrent"].T
    if backend is Backend.LINEAR:
        return raw, derivative
    bounded = 30 * np.tanh(raw / 30)
    return bounded, (1 - (bounded / 30) ** 2) * derivative


def kinetic_rates(model, u, du, clock, axis):
    up, down = paired_rate_function(model)(u)
    dup, ddown = rate_tangent(model, u, du)
    up, down = clock.kappa * up, clock.kappa * down
    dup, ddown = clock.kappa * dup, clock.kappa * ddown
    if axis is CreditAxis.LOG_RATE:
        dup, ddown = dup + up, ddown + down
    if not np.isfinite(up).all() or not np.isfinite(down).all() or np.any(up < 0) or np.any(down < 0):
        raise ArithmeticError("kinetic rate left the finite positive domain")
    if float((up + down).max()) > clock.domain_rate_bound:
        raise ArithmeticError("kinetic rate escaped the original whole-drive bound")
    return up, down, dup, ddown


def probability_step(model, params, x, state, eligibility, direction, clock, axis):
    value, tangent = observation(model, state), observation(model, eligibility)
    u, du = drive(params, x, value, tangent, direction, clock.backend)
    active, age = state[..., :26], state[..., 26:]
    eactive, eage = eligibility[..., :26], eligibility[..., 26:]
    release = age[..., 0, None] * model.geo["reset"]
    drelease = eage[..., 0, None] * model.geo["reset"]
    up, down, dup, ddown = kinetic_rates(model, u, du, clock, axis)
    half, ehalf, event, devent = propagate(active + 0.25 * release, eactive + 0.25 * drelease,
        up, down, dup, ddown, 0.5 * model.dt, clock.half_substeps, 1)
    half += 0.25 * release
    ehalf += 0.25 * drelease
    refractory = age.sum(-1) - 0.5 * age[..., 0] + event
    erefractory = eage.sum(-1) - 0.5 * eage[..., 0] + devent
    value = (half @ model.features[:26] + refractory[..., None] * model.features[26]).reshape(len(state), -1)
    tangent = (ehalf @ model.features[:26] + erefractory[..., None] * model.features[26]).reshape(len(state), -1)
    middle, dmiddle = drive(params, x, value, tangent, direction, clock.backend)
    up, down, dup, ddown = kinetic_rates(model, middle, dmiddle, clock, axis)
    p, e, event, devent = propagate(active + 0.5 * release, eactive + 0.5 * drelease,
        up, down, dup, ddown, model.dt, clock.full_substeps, 3)
    return (np.concatenate((p + 0.5 * release, age[..., 1:], event[..., None]), axis=-1),
        np.concatenate((e + 0.5 * drelease, eage[..., 1:], devent[..., None]), axis=-1))


def ordinary_proposal(model, u, du, state, eligibility, backend):
    value = u[..., None] / 10 * model.gain + model.threshold + 0.5 * state
    tangent = du[..., None] / 10 * model.gain + 0.5 * eligibility
    if backend is Backend.TANH:
        value = np.tanh(value)
        tangent = (1 - value ** 2) * tangent
    return value, tangent


def ordinary_step(model, params, x, state, eligibility, direction, clock, axis):
    obs, dobs = observation(model, state), observation(model, eligibility)
    u, du = drive(params, x, obs, dobs, direction, clock.backend)
    proposed, derivative = ordinary_proposal(model, u, du, state, eligibility, clock.backend)
    half_alpha, alpha = clock.arrays["half_alpha"], clock.arrays["alpha"]
    half = (1 - half_alpha) * state + half_alpha * proposed
    ehalf = (1 - half_alpha) * eligibility + half_alpha * derivative
    if axis is CreditAxis.LOG_RATE:
        ehalf += clock.arrays["half_dalpha"] * (proposed - state)
    middle, dmiddle = drive(params, x, observation(model, half), observation(model, ehalf), direction, clock.backend)
    proposed, derivative = ordinary_proposal(model, middle, dmiddle, half, ehalf, clock.backend)
    value = (1 - alpha) * state + alpha * proposed
    tangent = (1 - alpha) * eligibility + alpha * derivative
    if axis is CreditAxis.LOG_RATE:
        tangent += clock.arrays["dalpha"] * (proposed - state)
    return value, tangent


def step(model, params, x, state, eligibility, direction, clock, axis):
    if not isinstance(axis, CreditAxis):
        raise TypeError("declared kinetic credit axis required")
    if state.dtype != np.float64 or eligibility.dtype != np.float64 or state.shape != eligibility.shape:
        raise TypeError("complete FP64 state and same-shaped eligibility required")
    if direction.shape != params["recurrent"].shape or direction.dtype != np.float64:
        raise TypeError("complete original recurrent direction shape required")
    if axis is CreditAxis.LOG_RATE and np.any(direction != 0):
        raise ValueError("conditional log-rate axis cannot also modify R")
    if clock.backend is Backend.HCSN:
        result = probability_step(model, params, x, state, eligibility, direction, clock, axis)
    else:
        result = ordinary_step(model, params, x, state, eligibility, direction, clock, axis)
    # The owner retains both returned arrays before its full domain/current
    # checks. Do not erase real outputs merely because a later gate refuses.
    return result
