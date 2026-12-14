"""Continuous HCSN margin dynamics with an inward restoring field.

The inherited pricing approximation is unchanged. This module defines new
neural dynamics: a compact transition outside a protected core, no slowing of
the recovery/adaptation clocks, and SSPRK3 in explicit margin coordinates.
"""

import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from numpy.polynomial.chebyshev import chebder, chebval


HERE = Path(__file__).resolve().parent
REFERENCE = HERE / "reference"
TABLE_SHA = "917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8"
FIELD_SHA = "807a07ecba6341ea4f05884ead447e5e44b7fa2ce6f5d3aa3c1ec502f3c7e903"
if hashlib.sha256((REFERENCE / "liquidity_field.py").read_bytes()).hexdigest() != FIELD_SHA:
    raise ValueError("reference field identity mismatch")
SPEC = importlib.util.spec_from_file_location("hcsn_frozen_field", REFERENCE / "liquidity_field.py")
field = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(field)

LOW, HIGH = -1.0, 0.3
CORE_LOW, CORE_HIGH = -0.12, 0.2
MAX_STEP = 1.0 / 128.0


def smoothstep(value):
    """C1 scalar transition; complex inputs are one-sided derivative probes."""
    middle = 3 * value * value - 2 * value * value * value
    return np.where(value.real <= 0, 0, np.where(value.real >= 1, 1, middle))


def restoring(margin, strength=4.0):
    left = smoothstep((CORE_LOW - margin) / (CORE_LOW - LOW))
    right = smoothstep((margin - CORE_HIGH) / (HIGH - CORE_HIGH))
    return strength * (left - right)


class ConfinedFlow:
    """Fixed graph, three shared parameters and a triple (x,h,z) per cell.

    Theta is (coupling gain, adaptation rate, liquidity amplitude). A graph row
    has absolute sum <=1; the gain has absolute value <=.5. Exogenous input has
    absolute value <=.05. All integration occurs in margin, never absolute V.
    State ends in 3*cells; theta is shared (3,) or has the identical batch shape.
    Drive is scalar, cell-wise (cells,), or has the state batch shape plus cells.
    The mathematical domain is x in [-1,.3], h in [0,1.62], z in [-2,.6].
    """

    def __init__(self, graph=None, strength=4.0):
        self.graph = np.array([[0.0, 0.0], [1.0, 0.0]] if graph is None else graph,
                              dtype=np.float64)
        if (self.graph.ndim != 2 or self.graph.shape[0] != self.graph.shape[1]
                or not self.graph.size or not np.all(np.isfinite(self.graph))
                or np.any(np.abs(self.graph).sum(axis=1) > 1)):
            raise ValueError("finite square graph with row absolute sum <=1 required")
        if strength not in (0.0, 4.0):
            raise ValueError("only declared raw or confined dynamics are implemented")
        self.strength = strength
        self.cells = len(self.graph)
        self.static = field.prepare_numpy(REFERENCE / "liquidity_field_table_v1.json", TABLE_SHA)
        self.beta_coefficients = chebder(self.static["matrix"][:, 0]) / self.static["half"]

    def validate(self, state, theta):
        state, theta = np.asarray(state), np.asarray(theta)
        for name, value in (("state", state), ("theta", theta)):
            if (value.dtype not in (np.dtype("float64"), np.dtype("complex128"))
                    or not np.all(np.isfinite(value))):
                raise ValueError(name + " requires finite binary64 or complex probes")
        if (state.ndim < 1 or theta.ndim < 1
                or state.shape[-1] != 3 * self.cells or theta.shape[-1] != 3):
            raise ValueError("state or parameter shape")
        if theta.ndim != 1 and theta.shape[:-1] != state.shape[:-1]:
            raise ValueError("theta must be shared or match the state batch shape")
        low, high = np.tile([LOW, 0.0, -2.0], self.cells), np.tile([HIGH, 1.62, .6], self.cells)
        if np.any(state.real < low) or np.any(state.real > high):
            raise ValueError("state outside declared invariant rectangle")
        w, eta, amplitude = np.moveaxis(theta.real, -1, 0)
        if (np.any(abs(w) > .5) or np.any(eta < .3) or np.any(eta > 1.2)
                or np.any(abs(amplitude) > .00049)):
            raise ValueError("parameter guard")
        return state, theta

    def boundary(self, adaptation, theta):
        liquidity = self.static["mid"] + theta[..., 2, None] * np.tanh(adaptation)
        prepared = field.condition_numpy(self.static, liquidity)
        normalized = (liquidity - self.static["mid"]) / self.static["half"]
        beta_ell = chebval(normalized, self.beta_coefficients)
        beta_z = beta_ell * theta[..., 2, None] * (1 - np.tanh(adaptation) ** 2)
        return prepared, beta_z

    def rhs(self, state, theta, drive=0.0):
        state, theta = self.validate(state, theta)
        x, h, z = state[..., 0::3], state[..., 1::3], state[..., 2::3]
        prepared, beta_z = self.boundary(z, theta)
        values = field.channels_numpy(prepared, x)
        b, call, risk = np.moveaxis(values, -1, 0)
        external = np.asarray(drive)
        if not np.all(np.isfinite(external)) or np.any(abs(external.real) > .05):
            raise ValueError("external drive guard")
        if external.ndim and external.shape not in ((self.cells,), x.shape):
            raise ValueError("drive must be scalar, cell-wise, or match the state batch")
        incoming = external + theta[..., 0, None] * (b @ self.graph.T) / .001
        fa = -(1 + .25 * call / (1 + call)) * (x - .05) - 1.62 * risk + h + incoming
        dh = .03 * (1.62 * risk - h)
        dz = theta[..., 1, None] * (2 * x - z)
        # This is the coordinate transport dictated by x=a-b(z), counted once.
        dx = fa - beta_z * dz + restoring(x, self.strength)
        return np.stack((dx, dh, dz), axis=-1).reshape(state.shape)

    def absolute(self, state, theta):
        state, theta = self.validate(state, theta)
        b = self.boundary(state[..., 2::3], theta)[0]["b"]
        return np.stack((state[..., 0::3] + b, state[..., 1::3], state[..., 2::3]), -1).reshape(state.shape)

    def local_derivatives(self, state, theta, drive=0.0):
        """Derivative of the selected C1 branch, without finite differencing."""
        state, theta = self.validate(state, theta)
        if state.ndim != 1 or theta.ndim != 1:
            raise ValueError("local Jacobian requires one state and one parameter vector")
        n = state.size
        sy = np.broadcast_to(state, (n + 3, n)).astype(np.complex128).copy()
        st = np.broadcast_to(theta, (n + 3, 3)).astype(np.complex128).copy()
        epsilon = 1e-28
        sy[np.arange(n), np.arange(n)] += 1j * epsilon
        st[n + np.arange(3), np.arange(3)] += 1j * epsilon
        values = self.rhs(sy, st, drive)
        jacobian = (values.imag / epsilon).T
        return self.rhs(state, theta, drive), jacobian[:, :n], jacobian[:, n:]

    def step(self, state, theta, dt=MAX_STEP, derivatives=False, drive=0.0):
        """Autonomous or held-input SSPRK3; return the actual discrete Jacobian."""
        state, theta = self.validate(state, theta)
        if not np.isfinite(dt) or not 0 < dt <= MAX_STEP:
            raise ValueError("SSPRK3 step outside the declared bound")
        if not derivatives:
            first = state + dt * self.rhs(state, theta, drive)
            second = .75 * state + .25 * (first + dt * self.rhs(first, theta, drive))
            result = state / 3 + (2 / 3) * (second + dt * self.rhs(second, theta, drive))
            return result, None, None, (state, first, second, result)
        if np.asarray(state).ndim != 1:
            raise ValueError("discrete Jacobian qualification uses one initial state")
        identity = np.eye(state.size)
        f1, j1, p1 = self.local_derivatives(state, theta, drive)
        first = state + dt * f1
        a1, b1 = identity + dt * j1, dt * p1
        f2, j2, p2 = self.local_derivatives(first, theta, drive)
        second = .75 * state + .25 * (first + dt * f2)
        a2 = .75 * identity + .25 * (identity + dt * j2) @ a1
        b2 = .25 * ((identity + dt * j2) @ b1 + dt * p2)
        f3, j3, p3 = self.local_derivatives(second, theta, drive)
        result = state / 3 + (2 / 3) * (second + dt * f3)
        a3 = identity / 3 + (2 / 3) * (identity + dt * j3) @ a2
        b3 = (2 / 3) * ((identity + dt * j3) @ b2 + dt * p3)
        return result, a3, b3, (state, first, second, result)

    def terminal_loss(self, state, theta):
        absolute = self.absolute(state, theta)
        target = np.tile([0.0, .1, 0.0], self.cells)
        weights = np.tile([1.0, .3, .2], self.cells)
        return .5 * np.sum(weights * (absolute - target) ** 2, axis=-1)

    def terminal_derivatives(self, state, theta):
        state, theta = self.validate(state, theta)
        if state.ndim != 1 or theta.ndim != 1:
            raise ValueError("terminal derivative requires one state and one parameter vector")
        n, epsilon = state.size, 1e-28
        sy = np.broadcast_to(state, (n + 3, n)).astype(np.complex128).copy()
        st = np.broadcast_to(theta, (n + 3, 3)).astype(np.complex128).copy()
        sy[np.arange(n), np.arange(n)] += 1j * epsilon
        st[n + np.arange(3), np.arange(3)] += 1j * epsilon
        gradient = self.terminal_loss(sy, st).imag / epsilon
        return gradient[:n], gradient[n:]


def source_manifest():
    manifest = json.loads((REFERENCE / "SOURCE.json").read_text())
    for entry in manifest["files"]:
        if hashlib.sha256((REFERENCE / entry["path"]).read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError("retained reference changed")
    return {"reference": manifest, "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
