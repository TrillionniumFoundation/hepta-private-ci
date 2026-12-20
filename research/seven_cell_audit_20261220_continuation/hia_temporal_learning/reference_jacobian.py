"""Smooth, unrounded backward-Euler reference; no HIA or optimizer execution.

These derivatives belong to a real-valued surrogate evaluated in float64.
They are not derivatives through parameter-grid conversion or Q24 rounding.
"""

import math

import numpy as np


def _count(counters, key, value=1):
    if counters is not None:
        counters[key] = counters.get(key, 0) + value


def _inverse(parameters, delta, counters):
    p = np.asarray(parameters, dtype=np.float64)
    delta = float(delta)
    if p.shape != (4,) or not np.isfinite(p).all() or not math.isfinite(delta):
        raise ValueError("finite lambda, omega, vx, vy and delta required")
    if not (0.25 <= p[0] <= 2 and abs(p[1]) <= 3 and np.all(np.abs(p[2:]) <= 1)):
        raise ValueError("parameters must lie in the declared stable box")
    if not 0 <= delta <= 2:
        raise ValueError("delta must be in [0, 2]")
    a, b = 1 + delta * p[0], delta * p[1]
    inverse = np.array([[a, -b], [b, a]], dtype=np.float64) / (a * a + b * b)
    _count(counters, "resolvent_constructions")
    return p, delta, inverse


def _evaluate(state, parameters, delta, counters):
    h = np.asarray(state, dtype=np.float64)
    if h.shape != (2,) or not np.isfinite(h).all():
        raise ValueError("finite two-coordinate state required")
    p, delta, inverse = _inverse(parameters, delta, counters)
    result = inverse @ (h + delta * p[2:])
    if not np.isfinite(result).all():
        raise FloatingPointError("unrounded state is not finite")
    _count(counters, "double_be_forward_calls")
    return result, inverse, delta


def be_step(state, parameters, delta, counters=None):
    return _evaluate(state, parameters, delta, counters)[0]


def linearize(state, parameters, delta, counters=None):
    """Return z, dz/dh (2x2), and dz/d(lambda,omega,vx,vy) (2x4)."""
    result, inverse, delta = _evaluate(state, parameters, delta, counters)
    rotated = np.array([-result[1], result[0]])
    parameter_jacobian = np.column_stack(
        (-delta * (inverse @ result), delta * (inverse @ rotated), delta * inverse)
    )
    _count(counters, "analytic_linearizations")
    return result, inverse.copy(), parameter_jacobian


def bounded_parameters(raw, counters=None):
    """Smooth parameterization of the stable box; returns its diagonal Jacobian.

    Mathematical finite raw inputs map into the open intervals. Floating-point
    saturation may reach a closed endpoint, which remains feasible.
    """
    raw = np.asarray(raw, dtype=np.float64)
    if raw.shape != (4,) or not np.isfinite(raw).all():
        raise ValueError("finite four-coordinate raw parameter vector required")
    if raw[0] >= 0:
        sigmoid = 1 / (1 + math.exp(-float(raw[0])))
    else:
        small = math.exp(float(raw[0]))
        sigmoid = small / (1 + small)
    t = np.tanh(raw[1:])
    parameters = np.array([0.25 + 1.75 * sigmoid, 3 * t[0], t[1], t[2]])
    diagonal = np.array(
        [
            1.75 * sigmoid * (1 - sigmoid),
            3 * (1 - t[0] * t[0]),
            1 - t[1] * t[1],
            1 - t[2] * t[2],
        ]
    )
    _count(counters, "parameter_map_calls")
    return parameters, diagonal


def rollout(initial, parameters, deltas, counters=None):
    parameters, deltas = np.asarray(parameters), np.asarray(deltas)
    if parameters.shape != (len(deltas), 4) or deltas.ndim != 1:
        raise ValueError("one four-coordinate parameter row per time step required")
    initial = np.asarray(initial, dtype=np.float64)
    if initial.shape != (2,) or not np.isfinite(initial).all():
        raise ValueError("finite initial state required")
    states = np.empty((len(deltas) + 1, 2), dtype=np.float64)
    states[0] = initial
    for index, (parameter, delta) in enumerate(zip(parameters, deltas, strict=True)):
        states[index + 1] = be_step(states[index], parameter, delta, counters)
    _count(counters, "rollout_calls")
    return states


def discrete_adjoint(states, parameters, deltas, state_loss_gradients, counters=None):
    """Differentiate a fixed saved smooth trajectory, including loss at h0.

    Drives and parameters are treated as exogenous at each step. A learned
    state-dependent drive requires its additional chain-rule contribution.
    Explicit parameter-dependent loss terms are added by the caller.
    """
    states = np.asarray(states, dtype=np.float64)
    parameters = np.asarray(parameters, dtype=np.float64)
    deltas = np.asarray(deltas, dtype=np.float64)
    gradients = np.asarray(state_loss_gradients, dtype=np.float64)
    count = len(deltas)
    if (
        deltas.ndim != 1
        or states.shape != (count + 1, 2)
        or parameters.shape != (count, 4)
        or gradients.shape != states.shape
        or not np.isfinite(states).all()
        or not np.isfinite(gradients).all()
    ):
        raise ValueError("aligned finite trajectory and state-loss gradients required")
    parameter_gradients = np.zeros_like(parameters)
    adjoint = gradients[-1].copy()
    for index in range(count - 1, -1, -1):
        _, delta, inverse = _inverse(parameters[index], deltas[index], counters)
        pulled = inverse.T @ adjoint
        state = states[index + 1]
        rotated = np.array([-state[1], state[0]])
        parameter_gradients[index, 0] = -delta * float(pulled @ state)
        parameter_gradients[index, 1] = delta * float(pulled @ rotated)
        parameter_gradients[index, 2:] = delta * pulled
        adjoint = gradients[index] + pulled
        _count(counters, "adjoint_steps")
    _count(counters, "adjoint_calls")
    return adjoint, parameter_gradients
