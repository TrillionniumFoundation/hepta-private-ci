"""Shared NumPy SSPRK3 state/A/B core for prospective forward/adjoint comparison.

Both optimizers use these exact same local analytic derivatives and stages.
The inverse initial-coordinate chain and all four observation chains are explicit.
"""
import numpy as np

from independent_review import IndependentField

PARAMETER_SCALE = np.array([.5, .9, .00049])
PARAMETER_OFFSET = np.array([0., .3, 0.])


def theta_from_normalized(parameters):
    return PARAMETER_OFFSET + PARAMETER_SCALE * np.asarray(parameters)


def normalized_from_theta(theta):
    return (np.asarray(theta) - PARAMETER_OFFSET) / PARAMETER_SCALE


class SharedFlow:
    def __init__(self, table, protocol):
        self.protocol = protocol
        self.field = IndependentField(table, protocol["graph"], 4.)
        self.cells = len(protocol["graph"])
        self.rhs_calls = 0
        self.state_checks = 0
        self.panel_evaluations = 0

    def check_state(self, state):
        if state.shape != (3 * self.cells,) or state.dtype != np.float64 or not np.isfinite(state).all():
            raise ValueError("finite fp64 state shape")
        x, h, z = state[0::3], state[1::3], state[2::3]
        if not np.all((x >= -1) & (x <= .3) & (h >= 0) & (h <= 1.62) & (z >= -2) & (z <= .6)):
            raise ValueError("state outside invariant rectangle")
        self.state_checks += 1

    def initial(self, physical, theta):
        state = physical.copy()
        parameter_chain = np.zeros((state.size, 3))
        physical_chain = np.eye(state.size)
        for cell in range(self.cells):
            index = 3 * cell
            channel = self.field.channels(0., state[index + 2], theta[2])
            state[index] -= channel["b"]
            parameter_chain[index, 2] = -channel["be"]
            physical_chain[index, index + 2] = -channel["bz"]
        self.check_state(state)
        return state, parameter_chain, physical_chain

    def rhs(self, state, theta, drive):
        value, state_jacobian, parameters = self.field.evaluate(state, theta, drive)
        if not all(np.isfinite(a).all() for a in (value, state_jacobian, parameters)):
            raise ValueError("nonfinite local analytic derivative")
        self.rhs_calls += 1
        return value, state_jacobian, parameters

    def step(self, state, theta, drive, derivatives):
        dt = self.protocol["dt"]
        if not 0 < dt <= 1/128:
            raise ValueError("SSPRK3 step bound")
        self.check_state(state)
        f1, j1, p1 = self.rhs(state, theta, drive)
        first = state + dt * f1
        self.check_state(first)
        f2, j2, p2 = self.rhs(first, theta, drive)
        second_euler = first + dt * f2
        self.check_state(second_euler)
        second = .75 * state + .25 * second_euler
        self.check_state(second)
        f3, j3, p3 = self.rhs(second, theta, drive)
        third_euler = second + dt * f3
        self.check_state(third_euler)
        result = state / 3 + (2 / 3) * third_euler
        self.check_state(result)
        if not derivatives:
            return result, None, None
        identity = np.eye(state.size)
        a1, b1 = identity + dt * j1, dt * p1
        a2 = .75 * identity + .25 * (identity + dt * j2) @ a1
        b2 = .25 * ((identity + dt * j2) @ b1 + dt * p2)
        a3 = identity / 3 + (2 / 3) * (identity + dt * j3) @ a2
        b3 = (2 / 3) * ((identity + dt * j3) @ b2 + dt * p3)
        if not np.isfinite(a3).all() or not np.isfinite(b3).all():
            raise ValueError("nonfinite discrete A/B")
        return result, a3, b3

    def observation(self, state, theta):
        value, state_derivative = state.copy(), np.eye(state.size)
        direct = np.zeros((state.size, 3))
        for cell in range(self.cells):
            index = 3 * cell
            channel = self.field.channels(state[index], state[index + 2], theta[2])
            value[index] += channel["b"]
            state_derivative[index, index + 2] = channel["bz"]
            direct[index, 2] = channel["be"]
        return value, state_derivative, direct

    def evaluate(self, theta, panel, target=None, mode="value"):
        if mode not in ("value", "forward", "adjoint", "both"):
            raise ValueError("unknown differentiation mode")
        theta = np.asarray(theta, dtype=np.float64)
        if (theta.shape != (3,) or not np.isfinite(theta).all() or abs(theta[0]) > .5
                or not .3 <= theta[1] <= 1.2 or abs(theta[2]) > .00049):
            raise ValueError("parameter contract")
        initial = np.asarray(panel["physical_initial_state"], dtype=np.float64)
        drive = np.asarray(panel["drive_by_step"], dtype=np.float64)
        if initial.ndim != 2 or initial.shape[1] != 3 * self.cells or len(initial) == 0:
            raise ValueError("physical initial batch shape")
        if not np.isfinite(drive).all() or np.any(np.abs(drive) > .05):
            raise ValueError("external drive contract")
        if drive.shape != (self.protocol["steps"], len(initial), self.cells):
            raise ValueError("drive batch shape")
        use_forward, use_reverse = mode in ("forward", "both"), mode in ("adjoint", "both")
        if (use_forward or use_reverse) and target is None:
            raise ValueError("objective derivatives require a target")
        if target is not None:
            target = np.asarray(target, dtype=np.float64)
            if (target.shape != (len(self.protocol["observed_steps"]), len(initial), 3 * self.cells)
                    or not np.isfinite(target).all()):
                raise ValueError("finite target batch shape")
        count = len(initial) * len(self.protocol["observed_steps"]) * initial.shape[1]
        scales = np.asarray(self.protocol["channel_scales"] * self.cells)
        if scales.shape != (3 * self.cells,) or np.any(scales <= 0) or not np.isfinite(scales).all():
            raise ValueError("positive finite channel scales")
        all_values, all_sensitivity, all_initial_gradients = [], [], []
        reverse_parameter = np.zeros(3)
        for sample in range(len(initial)):
            state, initial_parameter, initial_physical = self.initial(initial[sample], theta)
            sensitivity = initial_parameter.copy()
            values, sensitivities, tape, observation_terms = [], [], [], {}
            observation_index = 0
            for step in range(self.protocol["steps"]):
                state, a, b = self.step(state, theta, drive[step, sample], use_forward or use_reverse)
                if use_forward:
                    sensitivity = a @ sensitivity + b
                if use_reverse:
                    tape.append((a, b))
                if step + 1 in self.protocol["observed_steps"]:
                    observed, oy, direct = self.observation(state, theta)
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
                adjoint = np.zeros(state.size)
                local_parameter = np.zeros(3)
                for step in range(self.protocol["steps"], 0, -1):
                    if step in observation_terms:
                        state_term, direct_term = observation_terms[step]
                        adjoint += state_term
                        local_parameter += direct_term
                    a, b = tape[step - 1]
                    local_parameter += b.T @ adjoint
                    adjoint = a.T @ adjoint
                local_parameter += initial_parameter.T @ adjoint
                reverse_parameter += local_parameter
                all_initial_gradients.append(initial_physical.T @ adjoint)
        observed = np.stack(all_values, axis=1)
        self.panel_evaluations += 1
        if not np.isfinite(observed).all():
            raise ValueError("nonfinite observed trajectory")
        output = {"observed": observed}
        if target is not None:
            residual = ((observed - target) / scales).ravel() / np.sqrt(count)
            output.update(residual=residual, mse=float(residual @ residual))
        if use_forward:
            tensor = np.stack(all_sensitivity, axis=1)
            jacobian = (tensor / scales[:, None]).reshape(-1, 3) * PARAMETER_SCALE / np.sqrt(count)
            output.update(jacobian=jacobian, forward_gradient=2 * jacobian.T @ output["residual"])
        if use_reverse:
            output.update(adjoint_gradient=PARAMETER_SCALE * reverse_parameter,
                          initial_physical_gradient=np.stack(all_initial_gradients))
        for key in ("residual", "mse", "jacobian", "forward_gradient", "adjoint_gradient", "initial_physical_gradient"):
            if key in output and not np.isfinite(output[key]).all():
                raise ValueError("nonfinite complete " + key)
        return output
