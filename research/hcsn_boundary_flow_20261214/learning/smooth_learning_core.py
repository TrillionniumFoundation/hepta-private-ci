"""Shared actual four-state N6/SSPRK3 core for one frozen learning task.

No field or receiver is reimplemented. Both learning directions consume the
same SmoothNoisyFlow.step A/B. Initial and observation coordinates are the
physical (a,h,z,w), with a=x+b(z,e), including their parameter/initial chains.
"""
import hashlib
from pathlib import Path
import sys

import numpy as np
from numpy.polynomial.chebyshev import chebval

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from smooth_receiver import SmoothNoisyFlow

PARAMETER_SCALE = np.array([.5, .9, .00019, 2.5])
PARAMETER_OFFSET = np.array([0., .3, .0003, .5])


def theta_from_normalized(parameters):
    return PARAMETER_OFFSET + PARAMETER_SCALE * np.asarray(parameters)


def normalized_from_theta(theta):
    return (np.asarray(theta) - PARAMETER_OFFSET) / PARAMETER_SCALE


class SharedSmoothFlow:
    def __init__(self, protocol):
        self.protocol, self.cells = protocol, len(protocol["graph"])
        self.flows = {}
        self.derivative_steps = self.primal_steps = self.initial_state_checks = 0
        self.panel_evaluations = 0
        self.stage_hasher = hashlib.sha256()
        self.stage_minimum = np.full(4, np.inf)
        self.stage_maximum = np.full(4, -np.inf)

    def flow(self, noise):
        noise = np.asarray(noise, dtype=np.float64)
        if noise.shape != (self.cells,) or not np.isfinite(noise).all():
            raise ValueError("finite sample-specific fixed message noise required")
        key = tuple(noise.tolist())
        if key not in self.flows:
            self.flows[key] = SmoothNoisyFlow(self.protocol["graph"], noise)
        return self.flows[key]

    def boundary(self, flow, z, theta):
        # Match the base neural field's b calculation, including its retained
        # table evaluation. Do not substitute the receiver's ideal inverse.
        prepared, bz = flow.base.boundary(z, theta[:3])
        tangent = np.tanh(z)
        liquidity = flow.base.static["mid"] + theta[2] * tangent
        node = (liquidity - flow.base.static["mid"]) / flow.base.static["half"]
        be = chebval(node, flow.base.beta_coefficients) * tangent
        if not all(np.isfinite(a).all() for a in (prepared["b"], bz, be)):
            raise ValueError("nonfinite physical boundary chain")
        return prepared["b"], bz, be

    def initial(self, flow, physical, theta):
        state = physical.copy()
        boundary, bz, be = self.boundary(flow, state[2::4], theta)
        state[0::4] -= boundary
        parameter_chain = np.zeros((state.size, 4))
        parameter_chain[0::4, 2] = -be
        physical_chain = np.eye(state.size)
        indices = np.arange(0, state.size, 4)
        physical_chain[indices, indices + 2] = -bz
        flow.validate(state, theta)
        self.initial_state_checks += 1
        return state, parameter_chain, physical_chain

    def step(self, flow, state, theta, drive, derivatives):
        result, a, b, stages = flow.step(state, theta, self.protocol["dt"],
                                         drive=drive, derivatives=derivatives)
        values = np.stack(stages)
        low = np.tile([-1., 0., -2., -2.], self.cells)
        high = np.tile([.3, 1.62, .6, .6], self.cells)
        if (values.shape != (6, 4 * self.cells) or not np.isfinite(values).all()
                or np.any(values < low) or np.any(values > high)):
            raise ValueError("actual SSPRK3 internal stage outside invariant box")
        self.stage_hasher.update(values.tobytes())
        channel_values = values.reshape(-1, 4)
        self.stage_minimum = np.minimum(self.stage_minimum, channel_values.min(axis=0))
        self.stage_maximum = np.maximum(self.stage_maximum, channel_values.max(axis=0))
        if derivatives:
            if not np.isfinite(a).all() or not np.isfinite(b).all():
                raise ValueError("nonfinite actual discrete A/B")
            self.derivative_steps += 1
        else:
            self.primal_steps += 1
        return result, a, b

    def observation(self, flow, state, theta):
        value, state_derivative = state.copy(), np.eye(state.size)
        direct = np.zeros((state.size, 4))
        boundary, bz, be = self.boundary(flow, state[2::4], theta)
        value[0::4] += boundary
        indices = np.arange(0, state.size, 4)
        state_derivative[indices, indices + 2] = bz
        direct[0::4, 2] = be
        return value, state_derivative, direct

    def counters(self):
        flows = list(self.flows.values())
        inverse_count = sum(flow.inverse_evaluations for flow in flows)
        expected = self.cells * (6 * self.derivative_steps + 3 * self.primal_steps)
        if inverse_count != expected:
            raise ValueError("actual inverse evaluation accounting mismatch")
        return {"panel_evaluations": self.panel_evaluations,
                "actual_ssprk3_derivative_steps": self.derivative_steps,
                "actual_ssprk3_primal_steps": self.primal_steps,
                "local_derivative_calls": 3 * self.derivative_steps,
                "actual_integrator_stage_state_vectors_checked": 6 * (self.derivative_steps + self.primal_steps),
                "initial_state_checks": self.initial_state_checks,
                "inverse_evaluations": inverse_count,
                "newton_iterations": 6 * inverse_count,
                "stage_state_bytes_sha256": self.stage_hasher.hexdigest(),
                "stage_channel_minimum": self.stage_minimum.tolist(),
                "stage_channel_maximum": self.stage_maximum.tolist(),
                "maximum_inverse_residual": max((flow.max_visited_inverse_residual for flow in flows), default=0.),
                "maximum_projection_displacement_from_hard_clip": max(
                    (flow.max_visited_projection_displacement for flow in flows), default=0.),
                "maximum_decoded_absolute_output": max(
                    (flow.max_visited_decoded_output for flow in flows), default=0.)}

    def evaluate(self, theta, panel, target=None, mode="value"):
        if mode not in ("value", "forward", "adjoint", "both"):
            raise ValueError("unknown differentiation mode")
        theta = np.asarray(theta, dtype=np.float64)
        if theta.shape != (4,) or not np.isfinite(theta).all():
            raise ValueError("four finite shared parameters required")
        initial = np.asarray(panel["physical_initial_state"], dtype=np.float64)
        drive = np.asarray(panel["drive_by_step"], dtype=np.float64)
        noise = np.asarray(panel["message_noise"], dtype=np.float64)
        dimension = 4 * self.cells
        observed_steps, steps = self.protocol["observed_steps"], self.protocol["steps"]
        if (not observed_steps or observed_steps != sorted(set(observed_steps))
                or observed_steps[0] < 1 or observed_steps[-1] > steps):
            raise ValueError("unique ordered observation steps required")
        if (initial.ndim != 2 or initial.shape[1] != dimension or len(initial) == 0
                or not np.isfinite(initial).all()):
            raise ValueError("finite physical initial batch required")
        if (drive.shape != (steps, len(initial), self.cells) or not np.isfinite(drive).all()
                or np.any(np.abs(drive) > .05) or noise.shape != (len(initial), self.cells)
                or not np.isfinite(noise).all()):
            raise ValueError("drive or known fixed message-noise contract")
        use_forward, use_reverse = mode in ("forward", "both"), mode in ("adjoint", "both")
        if (use_forward or use_reverse) and target is None:
            raise ValueError("derivatives require an observation target")
        if target is not None:
            target = np.asarray(target, dtype=np.float64)
            if target.shape != (len(observed_steps), len(initial), dimension) or not np.isfinite(target).all():
                raise ValueError("finite target shape required")
        count = len(initial) * len(observed_steps) * dimension
        scales = np.asarray(self.protocol["channel_scales"] * self.cells)
        if scales.shape != (dimension,) or np.any(scales <= 0) or not np.isfinite(scales).all():
            raise ValueError("positive channel scales required")
        all_values, all_sensitivity, all_initial_gradients = [], [], []
        reverse_parameter = np.zeros(4)
        for sample in range(len(initial)):
            flow = self.flow(noise[sample])
            state, initial_parameter, initial_physical = self.initial(flow, initial[sample], theta)
            sensitivity = initial_parameter.copy()
            values, sensitivities, tape, observation_terms = [], [], [], {}
            observation_index = 0
            for step in range(steps):
                state, a, b = self.step(flow, state, theta, drive[step, sample], use_forward or use_reverse)
                if use_forward:
                    sensitivity = a @ sensitivity + b
                if use_reverse:
                    tape.append((a, b))
                if step + 1 in observed_steps:
                    observed, oy, direct = self.observation(flow, state, theta)
                    values.append(observed)
                    if use_forward:
                        sensitivities.append(oy @ sensitivity + direct)
                    if use_reverse:
                        physical_gradient = 2 * (observed - target[observation_index, sample]) / scales**2 / count
                        observation_terms[step + 1] = (oy.T @ physical_gradient, direct.T @ physical_gradient)
                    observation_index += 1
            all_values.append(np.stack(values))
            if use_forward:
                all_sensitivity.append(np.stack(sensitivities))
            if use_reverse:
                adjoint, local_parameter = np.zeros(dimension), np.zeros(4)
                for step in range(steps, 0, -1):
                    if step in observation_terms:
                        state_term, direct_term = observation_terms[step]
                        adjoint += state_term
                        local_parameter += direct_term
                    a, b = tape[step - 1]
                    local_parameter += b.T @ adjoint
                    adjoint = a.T @ adjoint
                reverse_parameter += local_parameter + initial_parameter.T @ adjoint
                all_initial_gradients.append(initial_physical.T @ adjoint)
        observed = np.stack(all_values, axis=1)
        self.panel_evaluations += 1
        output = {"observed": observed}
        if target is not None:
            residual = ((observed - target) / scales).ravel() / np.sqrt(count)
            output.update(residual=residual, mse=float(residual @ residual))
        if use_forward:
            tensor = np.stack(all_sensitivity, axis=1)
            jacobian = (tensor / scales[:, None]).reshape(-1, 4) * PARAMETER_SCALE / np.sqrt(count)
            output.update(jacobian=jacobian, forward_gradient=2 * jacobian.T @ output["residual"])
        if use_reverse:
            output.update(adjoint_gradient=PARAMETER_SCALE * reverse_parameter,
                          initial_physical_gradient=np.stack(all_initial_gradients))
        for key, value in output.items():
            if not np.isfinite(value).all():
                raise ValueError("nonfinite complete " + key)
        return output
