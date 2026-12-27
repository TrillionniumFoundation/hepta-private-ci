"""Batched F64 reference and adjoint of the existing full-law HCSNQ001 model.

The equations follow codex-rs/hepta-neuron/src/hcsn_qvi.rs and the retained
qvi_sensitivity reverse sweep. Batching changes array layout, not the physical
grid, moving-boundary law, first-passage flux, reset or FIFO delay. This module
is a research reference; the Rust model remains the native implementation.
"""
from dataclasses import dataclass
import math

import numpy as np


CELLS, ACTIVE, AGE = 8, 40, 8
MU, SIGMA, R, Q, RESET = -.5, .25, .5, 1., .2
LOW, HIGH, RELAXATION, LENGTH = -.45, -.05, 1.5, 2.
SPAN, SPACING, DT, TAU = HIGH - LOW, .05, .0125, .1
DIFFUSION = .5 * SIGMA**2
KAPPA = (math.sqrt(MU * MU + 2 * R * SIGMA**2) + MU) / SIGMA**2
DELTA, MISSING = math.exp(-R * TAU), -math.expm1(-R * TAU)
SCALE = Q / (R * KAPPA) * (KAPPA * LENGTH + math.expm1(-KAPPA * LENGTH))
CENTERS = (np.arange(ACTIVE) + .5) * SPACING
CALL = Q / (R * KAPPA) * (KAPPA * CENTERS + np.expm1(-KAPPA * CENTERS)) / SCALE
PSI = np.exp(-KAPPA * CENTERS) * (2 - np.exp(-KAPPA * CENTERS))
WAITING = np.exp(-R * (np.arange(AGE) + .5) * DT)
KILL = 2 * DIFFUSION / SPACING**2


def sigmoid(x):
    x = np.asarray(x, dtype=np.float64)
    e = np.exp(-np.abs(x))
    return np.where(x >= 0, 1 / (1 + e), e / (1 + e))


def sigmoid_derivative(x):
    """Match the retained native tangent even when sigmoid rounds to one."""
    e = np.exp(-np.abs(np.asarray(x, dtype=np.float64)))
    return e / (1+e)**2


@dataclass
class State:
    boundary: np.ndarray
    active: np.ndarray
    age: np.ndarray
    escape: np.ndarray

    def copy(self):
        return State(*(a.copy() for a in self.arrays()))

    def arrays(self):
        return self.boundary, self.active, self.age, self.escape

    def flat(self):
        return np.concatenate([a.reshape(len(self.boundary), -1) for a in self.arrays()], axis=1)

    def validate(self):
        n = len(self.boundary)
        expected = [(n, 8), (n, 8, 40), (n, 8, 8), (n, 8)]
        for a, shape in zip(self.arrays(), expected):
            if a.shape != shape or a.dtype != np.float64 or not np.isfinite(a).all():
                raise ValueError("invalid full-law state array")
        if n == 0 or np.any(self.boundary < LOW - 2e-14) or np.any(self.boundary > HIGH + 2e-14):
            raise ValueError("invalid boundary")
        if min(a.min() for a in (self.active, self.age, self.escape)) < -2e-14:
            raise ValueError("negative probability")
        error = np.max(np.abs(self.active.sum(2) + self.age.sum(2) + self.escape - 1))
        if error > 1e-9:
            raise ValueError("probability mass is not one")
        return float(error)


def zero_cotangent(state):
    return State(*(np.zeros_like(a) for a in state.arrays()))


def deposition(boundary):
    """Cardinal B3 deposit and derivative with respect to the boundary.

    Differentiate the floating normalization too. The branch joins are C2 in
    real arithmetic; a finite numerical check is not a global IEEE theorem.
    """
    b = np.asarray(boundary, dtype=np.float64)
    if not np.isfinite(b).all() or np.any(b < LOW - 2e-14) or np.any(b > HIGH + 2e-14):
        raise ValueError("invalid deposition boundary")
    coordinate = (RESET - b) / SPACING - .5
    base = np.floor(coordinate).astype(np.int64)
    t = coordinate - base
    w = np.stack(((1-t)**3, 3*t**3-6*t*t+4, -3*t**3+3*t*t+3*t+1, t**3), axis=-1) / 6
    dw = np.stack((-3*(1-t)**2, 9*t*t-12*t, -9*t*t+6*t+3, 3*t*t), axis=-1) / (-6*SPACING)
    total, dtotal = w.sum(-1, keepdims=True), dw.sum(-1, keepdims=True)
    dw = (dw*total - w*dtotal) / total**2
    w = w / total
    indices = base[..., None] + np.arange(-1, 3)
    if indices.min() < 0 or indices.max() >= ACTIVE:
        raise ValueError("deposit support outside active grid")
    out = np.zeros(b.shape + (ACTIVE,), dtype=np.float64)
    derivative = np.zeros_like(out)
    np.put_along_axis(out, indices, w, axis=-1)
    np.put_along_axis(derivative, indices, dw, axis=-1)
    return out, derivative


def initial_state(parameters, inputs, adapter=None):
    """Cold-start boundary residual, with zero residual exactly the old state.

    adapter is an 8 by 6 array: five feature coefficients then one intercept.
    Refractory and escape mass start at zero. It is not a warm-start law.
    """
    p, x = np.asarray(parameters, dtype=np.float64), np.asarray(inputs, dtype=np.float64)
    if p.shape != (76,) or x.ndim != 2 or x.shape[1] != 5 or not np.isfinite(p).all() or not np.isfinite(x).all():
        raise ValueError("expected 76 body parameters and N by 5 inputs")
    raw = np.broadcast_to(p[68:76], (len(x), 8)).copy()
    if adapter is not None:
        a = np.asarray(adapter, dtype=np.float64)
        if a.shape != (8, 6) or not np.isfinite(a).all():
            raise ValueError("invalid initial-state adapter")
        raw += x @ a[:, :5].T + a[:, 5]
    s = sigmoid(raw)
    boundary = LOW + SPAN * s
    active, _ = deposition(boundary)
    state = State(boundary, active, np.zeros((len(x), 8, 8)), np.zeros((len(x), 8)))
    state.validate()
    return state


def initial_pullback(parameters, inputs, adapter, state, cotangent):
    """The sole initial geometry chain; dynamics return the full cotangent."""
    _, derivative = deposition(state.boundary)
    bbar = cotangent.boundary + np.sum(cotangent.active * derivative, axis=2)
    raw = parameters[68:76][None, :] + (0 if adapter is None else inputs @ adapter[:, :5].T + adapter[:, 5])
    raw_bar = bbar * SPAN * sigmoid_derivative(raw)
    parameter_bar = np.zeros(76)
    parameter_bar[68:76] = raw_bar.sum(axis=0)
    input_bar = np.zeros_like(inputs)
    adapter_bar = None
    if adapter is not None:
        adapter_bar = np.concatenate((raw_bar.T @ inputs, raw_bar.sum(0)[:, None]), axis=1)
        input_bar = raw_bar @ adapter[:, :5]
    return parameter_bar, input_bar, adapter_bar


def phase_fields(boundary):
    hit = np.exp(-KAPPA * (RESET-boundary))
    psi_reset = hit * (2-hit)
    denominator = 1 - DELTA * psi_reset
    amplitude = MISSING / denominator
    psi_b = 2 * KAPPA * hit * (1-hit)
    amplitude_b = MISSING * DELTA * psi_b / denominator**2
    intervention = Q/R * (boundary + SIGMA**2*KAPPA/(2*R))
    reset = intervention + Q/(R*KAPPA) * (KAPPA*(RESET-boundary) + np.expm1(-KAPPA*(RESET-boundary)))
    return amplitude, amplitude_b, psi_reset, psi_b, intervention, reset, Q/R*hit


@dataclass
class Step:
    state: State
    observations: np.ndarray
    drive: np.ndarray
    target: np.ndarray
    velocity: np.ndarray
    events: np.ndarray


def step(parameters, state, inputs):
    p = parameters
    amplitude, _, psi_reset, _, intervention, reset, _ = phase_fields(state.boundary)
    weighted_age = state.age @ WAITING
    observations = np.stack((state.active @ CALL + (weighted_age*reset-state.age.sum(2)*intervention)/SCALE,
                             amplitude * (state.active @ PSI + weighted_age*psi_reset)), axis=2)
    gains = np.logaddexp(0, p[28:44].reshape(8, 2)) * np.array([-1., 1.])
    if np.any(gains == 0) or not np.isfinite(gains).all():
        raise ValueError("nonpositive or nonfinite gain")
    normalized = 2*(state.boundary-LOW)/SPAN-1
    drive = p[20:28] + np.sum(observations*gains, axis=2) + normalized*p[44:52]
    drive[:, :4] += inputs @ p[:20].reshape(4, 5).T
    drive[:, 4:] += normalized[:, :4] @ p[52:68].reshape(4, 4).T
    target = LOW + SPAN*sigmoid(drive)
    velocity = RELAXATION*(target-state.boundary)
    boundary = state.boundary + DT*velocity
    relative = MU-velocity
    right = DIFFUSION/SPACING**2 + relative/(2*SPACING)
    left = DIFFUSION/SPACING**2 - relative/(2*SPACING)
    stay = np.broadcast_to((1-DT*(right+left))[:, :, None], state.active.shape).copy()
    stay[:, :, 0] = 1-DT*(right+KILL)
    stay[:, :, -1] = 1-DT*(left+KILL)
    if min(right.min(), left.min(), stay.min()) < 0:
        raise ValueError("positivity/CFL violation")
    active = state.active*stay
    active[:, :, 1:] += DT*right[:, :, None]*state.active[:, :, :-1]
    active[:, :, :-1] += DT*left[:, :, None]*state.active[:, :, 1:]
    dep, _ = deposition(boundary)
    active += state.age[:, :, 0, None] * dep
    events = DT*KILL*state.active[:, :, 0]
    age = np.concatenate((state.age[:, :, 1:], events[:, :, None]), axis=2)
    escape = state.escape + DT*KILL*state.active[:, :, -1]
    next_state = State(boundary, active, age, escape)
    next_state.validate()
    return Step(next_state, observations, drive, target, velocity, events)


@dataclass
class Rollout:
    parameters: np.ndarray
    inputs: np.ndarray
    initial: State
    steps: list

    def state(self, depth):
        if depth < 0 or depth > len(self.steps):
            raise ValueError("depth outside retained trajectory")
        return self.initial if depth == 0 else self.steps[depth-1].state

    def features(self, depth):
        final = 2*(self.state(depth).boundary[:, 4:]-LOW)/SPAN-1
        if depth == 0:
            mean = final
        else:
            mean = sum(2*(s.state.boundary[:, 4:]-LOW)/SPAN-1 for s in self.steps[:depth])/depth
        return np.concatenate((mean, final), axis=1)


def rollout(parameters, inputs, length, *, adapter=None, state=None):
    p, x = np.asarray(parameters, dtype=np.float64), np.asarray(inputs, dtype=np.float64)
    if p.shape != (76,) or not np.isfinite(p).all() or not isinstance(length, int) or not 0 <= length <= 16384:
        raise ValueError("invalid model or length")
    if x.ndim == 2 and x.shape[1] == 5:
        held = x
        sequence = np.broadcast_to(x, (length,) + x.shape)
    elif x.ndim == 3 and x.shape[0] == length and x.shape[2] == 5 and length > 0:
        sequence, held = x, x[0]
    else:
        raise ValueError("expected held N by 5 or time by N by 5 inputs")
    if not np.isfinite(x).all():
        raise ValueError("nonfinite input")
    initial = initial_state(p, held, adapter) if state is None else state.copy()
    initial.validate()
    if len(initial.boundary) != len(held):
        raise ValueError("initial-state batch mismatch")
    history, current = [], initial
    for input_tick in sequence:
        tick = step(p, current, input_tick)
        history.append(tick)
        current = tick.state
    return Rollout(p.copy(), np.array(sequence, copy=True), initial, history)


def feature_cotangents(trace, by_depth):
    bars = np.zeros((len(trace.steps)+1, len(trace.initial.boundary), 8))
    for depth, feature_bar in by_depth.items():
        if feature_bar.shape != (len(trace.initial.boundary), 8) or not 0 <= depth <= len(trace.steps):
            raise ValueError("invalid feature cotangent")
        bars[depth, :, 4:] += feature_bar[:, 4:]*2/SPAN
        if depth == 0:
            bars[0, :, 4:] += feature_bar[:, :4]*2/SPAN
        else:
            bars[1:depth+1, :, 4:] += feature_bar[None, :, :4]*2/(SPAN*depth)
    return bars


def pullback(trace, boundary_cotangents, terminal=None):
    """One complete backward sweep, returning initial-state and input bars.

    No initial-deposit derivative is applied here. initial_pullback owns that
    chain, so an input used for initialization and held drive is counted once
    at initialization and once for every actual driven tick.
    """
    p, n = trace.parameters, len(trace.initial.boundary)
    bars = np.asarray(boundary_cotangents, dtype=np.float64)
    if bars.shape != (len(trace.steps)+1, n, 8) or not np.isfinite(bars).all():
        raise ValueError("invalid boundary cotangents")
    bar = zero_cotangent(trace.state(len(trace.steps))) if terminal is None else terminal.copy()
    if any(a.shape != b.shape for a, b in zip(bar.arrays(), trace.initial.arrays())):
        raise ValueError("terminal cotangent shape mismatch")
    if any(not np.isfinite(a).all() for a in bar.arrays()):
        raise ValueError("nonfinite terminal cotangent")
    parameter_bar, input_bar = np.zeros(76), np.zeros_like(trace.inputs)
    gains = np.logaddexp(0, p[28:44].reshape(8, 2))*np.array([-1., 1.])
    gain_derivative = sigmoid(p[28:44].reshape(8, 2))*np.array([-1., 1.])
    for t in range(len(trace.steps)-1, -1, -1):
        old, current = trace.state(t), trace.steps[t]
        bar.boundary += bars[t+1]
        previous = zero_cotangent(old)
        previous.escape += bar.escape
        dep, dep_b = deposition(current.state.boundary)
        boundary_bar = bar.boundary + old.age[:, :, 0]*np.sum(bar.active*dep_b, axis=2)
        previous.age[:, :, 0] += np.sum(bar.active*dep, axis=2)
        previous.age[:, :, 1:] += bar.age[:, :, :-1]
        relative = MU-current.velocity
        right = DIFFUSION/SPACING**2 + relative/(2*SPACING)
        left = DIFFUSION/SPACING**2 - relative/(2*SPACING)
        stay = np.broadcast_to((1-DT*(right+left))[:, :, None], old.active.shape).copy()
        stay[:, :, 0] = 1-DT*(right+KILL)
        stay[:, :, -1] = 1-DT*(left+KILL)
        previous.active += stay*bar.active
        previous.active[:, :, :-1] += DT*right[:, :, None]*bar.active[:, :, 1:]
        previous.active[:, :, 1:] += DT*left[:, :, None]*bar.active[:, :, :-1]
        previous.active[:, :, 0] += DT*KILL*bar.age[:, :, -1]
        previous.active[:, :, -1] += DT*KILL*bar.escape
        flux_bar = DT*(bar.active[:, :, 1:]-bar.active[:, :, :-1])
        velocity_bar = DT*boundary_bar - np.sum(flux_bar*(old.active[:, :, :-1]+old.active[:, :, 1:]), axis=2)/(2*SPACING)
        previous.boundary += boundary_bar-RELAXATION*velocity_bar
        drive_bar = RELAXATION*SPAN*sigmoid_derivative(current.drive)*velocity_bar
        parameter_bar[20:28] += drive_bar.sum(0)
        parameter_bar[:20] += (drive_bar[:, :4].T @ trace.inputs[t]).ravel()
        input_bar[t] = drive_bar[:, :4] @ p[:20].reshape(4, 5)
        normalized = 2*(old.boundary-LOW)/SPAN-1
        parameter_bar[44:52] += np.sum(drive_bar*normalized, axis=0)
        previous.boundary += drive_bar*p[44:52]*2/SPAN
        parameter_bar[52:68] += (drive_bar[:, 4:].T @ normalized[:, :4]).ravel()
        previous.boundary[:, :4] += drive_bar[:, 4:] @ p[52:68].reshape(4, 4)*2/SPAN
        parameter_bar[28:44] += np.sum(drive_bar[:, :, None]*current.observations*gain_derivative, axis=0).ravel()
        observation_bar = drive_bar[:, :, None]*gains
        cb, rb = observation_bar[:, :, 0], observation_bar[:, :, 1]
        amplitude, amplitude_b, psi_reset, psi_b, intervention, reset, reset_b = phase_fields(old.boundary)
        weighted_age, age_mass = old.age @ WAITING, old.age.sum(2)
        previous.boundary += cb*(weighted_age*reset_b-age_mass*Q/R)/SCALE
        previous.boundary += rb*(amplitude_b*(old.active @ PSI + weighted_age*psi_reset)+amplitude*weighted_age*psi_b)
        previous.active += cb[:, :, None]*CALL + (rb*amplitude)[:, :, None]*PSI
        previous.age += cb[:, :, None]*(reset[:, :, None]*WAITING-intervention[:, :, None])/SCALE
        previous.age += (rb*amplitude*psi_reset)[:, :, None]*WAITING
        bar = previous
    bar.boundary += bars[0]
    if any(not np.isfinite(a).all() for a in (parameter_bar, input_bar, *bar.arrays())):
        raise FloatingPointError("nonfinite full-law adjoint")
    return parameter_bar, input_bar, bar
