"""Separate four-state HCSN prototype with a causal decoded-boundary wire.

This changes the inter-cell coupling model. It leaves the original three-state
implementation and all retained financial reference bytes unchanged. The
connected prototype is clean and calibrated: each receiver knows the sender's
boundary amplitude, and no noisy or saturated messages are admitted here.
"""

import hashlib
import importlib.util
from pathlib import Path

import numpy as np
from numpy.polynomial.chebyshev import chebval


HERE = Path(__file__).resolve().parent
BASE_SHA = "611ec6ee3006b4909648e70a3181f2c776b596504a5f223b844f82e76d47df3a"
if hashlib.sha256((HERE / "confinement.py").read_bytes()).hexdigest() != BASE_SHA:
    raise ValueError("frozen confinement dependency changed")
SPEC = importlib.util.spec_from_file_location("causal_network_confined_base", HERE / "confinement.py")
base_module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(base_module)

MAX_STEP = 1 / 128
STATE_LOW = np.array([-1.0, 0.0, -2.0, -2.0], dtype=np.float64)
STATE_HIGH = np.array([0.3, 1.62, 0.6, 0.6], dtype=np.float64)


class AugmentedFlow:
    """A fixed graph, four shared parameters and (x,h,z,w) per cell.

    Theta = (coupling gain, eta, positive boundary amplitude, receiver ratio).
    Receiver alpha = eta * ratio. A row of graph has absolute sum <= 1.
    The neural field uses the actual numeric boundary-inverse round trip.
    Its derivatives use the clean calibrated implicit inverse identity.
    """

    def __init__(self, graph):
        self.graph = np.asarray(graph, dtype=np.float64)
        if (self.graph.ndim != 2 or not self.graph.size
                or self.graph.shape[0] != self.graph.shape[1]
                or not np.all(np.isfinite(self.graph))
                or np.any(np.abs(self.graph).sum(axis=1) > 1)):
            raise ValueError("finite square graph with row absolute sum <= 1 required")
        self.cells = len(self.graph)
        self.base = base_module.ConfinedFlow(np.zeros_like(self.graph))
        self.neural_indices = np.arange(4 * self.cells).reshape(self.cells, 4)[:, :3].ravel()
        self.inverse_evaluations = 0
        self.max_visited_inverse_error = 0.0
        self.max_visited_decoded_output = 0.0

    def validate(self, state, theta):
        state, theta = np.asarray(state), np.asarray(theta)
        if (state.dtype != np.float64 or theta.dtype != np.float64
                or not np.all(np.isfinite(state)) or not np.all(np.isfinite(theta))):
            raise ValueError("finite float64 states and parameters required")
        if (state.ndim < 1 or state.shape[-1] != 4 * self.cells
                or theta.ndim < 1 or theta.shape[-1] != 4):
            raise ValueError("state or parameter shape")
        if theta.ndim != 1 and theta.shape[:-1] != state.shape[:-1]:
            raise ValueError("theta must be shared or match state batches")
        low, high = np.tile(STATE_LOW, self.cells), np.tile(STATE_HIGH, self.cells)
        if np.any(state < low) or np.any(state > high):
            raise ValueError("state outside augmented invariant rectangle")
        gain, eta, amplitude, ratio = np.moveaxis(theta, -1, 0)
        if (np.any(np.abs(gain) > .5) or np.any(eta < .3) or np.any(eta > 1.2)
                or np.any(amplitude < .0003) or np.any(amplitude > .00049)
                or np.any(ratio < .5) or np.any(ratio > 3.0)):
            raise ValueError("augmented parameter guard")
        return state, theta

    def neural_state(self, state):
        return state[..., self.neural_indices]

    def inverse_boundary(self, message, amplitude):
        """Monotone table inverse receiving only the boundary and calibration.

        Newton operates in t=tanh(z), whose boundary relation is nearly affine.
        Iterates stay in the declared inverse interval; they are not neuron
        state clips. Six iterations are fixed by the retained protocol.
        """
        static = self.base.static
        t_low, t_high = np.tanh(-2.0), np.tanh(.6)

        def boundary_t(t):
            liquidity = static["mid"] + amplitude * t
            prepared = base_module.field.condition_numpy(static, liquidity)
            scaled = (liquidity - static["mid"]) / static["half"]
            beta_ell = chebval(scaled, self.base.beta_coefficients)
            return prepared["b"] / .001, amplitude * beta_ell / .001

        midpoint_message, midpoint_slope = boundary_t(np.zeros_like(message))
        t = np.clip((message - midpoint_message) / midpoint_slope, t_low, t_high)
        for _ in range(6):
            value, slope = boundary_t(t)
            if not np.all(slope > 0):
                raise ValueError("nonmonotone message inverse")
            t = np.clip(t - (value - message) / slope, t_low, t_high)
        # atanh(tanh(endpoint)) may differ by one ulp from the stated endpoint.
        # Return the corresponding closed-interval endpoint in that case.
        decoded = np.clip(np.arctanh(t), -2.0, .6)
        if not np.all(np.isfinite(decoded)):
            raise ValueError("nonfinite message inverse")
        return decoded

    def wire(self, state, theta):
        z, w = state[..., 2::4], state[..., 3::4]
        message = self.base.boundary(z, theta[..., :3])[0]["b"] / .001
        received_z = self.inverse_boundary(message, theta[..., 2, None])
        ratio = theta[..., 3, None]
        output = ratio * received_z / 2 + (1 - ratio) * w / 2
        self.inverse_evaluations += int(received_z.size)
        self.max_visited_inverse_error = max(
            self.max_visited_inverse_error, float(np.max(np.abs(received_z - z)))
        )
        self.max_visited_decoded_output = max(
            self.max_visited_decoded_output, float(np.max(np.abs(output)))
        )
        return message, received_z, output

    def rhs(self, state, theta, drive=0.0):
        state, theta = self.validate(state, theta)
        neural = self.neural_state(state)
        original = self.base.rhs(neural, theta[..., :3], drive)
        _, received_z, decoded = self.wire(state, theta)
        dx, dh, dz = original[..., 0::3], original[..., 1::3], original[..., 2::3]
        dx = dx + theta[..., 0, None] * (decoded @ self.graph.T)
        dw = theta[..., 1, None] * theta[..., 3, None] * (received_z - state[..., 3::4])
        return np.stack((dx, dh, dz, dw), axis=-1).reshape(state.shape)

    def local_derivatives(self, state, theta, drive=0.0):
        """First derivative of the clean calibrated mathematical vector field.

        Both emission and receiver calibration depend on amplitude. Implicit
        differentiation of g_inverse(g(z;e);e) gives dz and zero direct de.
        This uses the actual numerical forward value and the exact implicit
        first derivative; whole-program differences independently check it.
        """
        state, theta = self.validate(state, theta)
        if state.ndim != 1 or theta.ndim != 1:
            raise ValueError("local derivatives require one state and theta")
        value = self.rhs(state, theta, drive)
        _, neural_j, neural_p = self.base.local_derivatives(
            self.neural_state(state), theta[:3], drive
        )
        jacobian = np.zeros((state.size, state.size), dtype=np.float64)
        parameters = np.zeros((state.size, 4), dtype=np.float64)
        jacobian[np.ix_(self.neural_indices, self.neural_indices)] = neural_j
        parameters[self.neural_indices, :3] = neural_p
        gain, eta, _, ratio = theta
        _, received_z, decoded = self.wire(state, theta)
        x_indices = np.arange(0, state.size, 4)
        z_indices = x_indices + 2
        w_indices = x_indices + 3
        jacobian[np.ix_(x_indices, z_indices)] += gain * ratio * self.graph / 2
        jacobian[np.ix_(x_indices, w_indices)] += gain * (1 - ratio) * self.graph / 2
        parameters[x_indices, 0] += self.graph @ decoded
        parameters[x_indices, 3] += gain * (
            self.graph @ ((received_z - state[3::4]) / 2)
        )
        jacobian[w_indices, z_indices] = eta * ratio
        jacobian[w_indices, w_indices] = -eta * ratio
        parameters[w_indices, 1] = ratio * (received_z - state[3::4])
        parameters[w_indices, 3] = eta * (received_z - state[3::4])
        return value, jacobian, parameters

    def step(self, state, theta, dt=MAX_STEP, drive=0.0, derivatives=False):
        state, theta = self.validate(state, theta)
        if not np.isfinite(dt) or not 0 < dt <= MAX_STEP:
            raise ValueError("step outside the retained SSPRK bound")
        if derivatives and (state.ndim != 1 or theta.ndim != 1):
            raise ValueError("discrete derivative qualification requires one state")
        if derivatives:
            identity = np.eye(state.size)
            f1, j1, p1 = self.local_derivatives(state, theta, drive)
        else:
            f1 = self.rhs(state, theta, drive)
        first = state + dt * f1
        self.validate(first, theta)
        if derivatives:
            a1, b1 = identity + dt * j1, dt * p1
            f2, j2, p2 = self.local_derivatives(first, theta, drive)
        else:
            f2 = self.rhs(first, theta, drive)
        second_euler = first + dt * f2
        self.validate(second_euler, theta)
        second = state + .25 * (second_euler - state)
        self.validate(second, theta)
        if derivatives:
            a2 = identity + .25 * ((identity + dt * j2) @ a1 - identity)
            b2 = .25 * ((identity + dt * j2) @ b1 + dt * p2)
            f3, j3, p3 = self.local_derivatives(second, theta, drive)
        else:
            f3 = self.rhs(second, theta, drive)
        third_euler = second + dt * f3
        self.validate(third_euler, theta)
        result = state + (2 / 3) * (third_euler - state)
        self.validate(result, theta)
        if derivatives:
            a3 = identity + (2 / 3) * ((identity + dt * j3) @ a2 - identity)
            b3 = (2 / 3) * ((identity + dt * j3) @ b2 + dt * p3)
        else:
            a3, b3 = None, None
        return result, a3, b3, (
            state, first, second_euler, second, third_euler, result
        )

    def terminal_loss(self, state, theta):
        state, theta = self.validate(state, theta)
        return (
            self.base.terminal_loss(self.neural_state(state), theta[..., :3])
            + .05 * np.sum(state[..., 3::4] ** 2, axis=-1)
        )

    def terminal_derivatives(self, state, theta):
        state, theta = self.validate(state, theta)
        neural_gradient, parameter_gradient = self.base.terminal_derivatives(
            self.neural_state(state), theta[:3]
        )
        state_gradient = np.zeros(state.size, dtype=np.float64)
        state_gradient[self.neural_indices] = neural_gradient
        state_gradient[3::4] = .1 * state[3::4]
        return state_gradient, np.r_[parameter_gradient, 0.0]


def source_manifest():
    return {
        "prototype_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "base_sha256": BASE_SHA,
        "financial_table_sha256": base_module.TABLE_SHA,
        "financial_field_sha256": base_module.FIELD_SHA,
    }
