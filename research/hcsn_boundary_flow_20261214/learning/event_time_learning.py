"""First downward event of the actual smooth-receiver SSPRK3 program.

The event is an explicitly declared interpolation of two discrete endpoints.
Its local gradient is an endpoint injection followed by the real A/B adjoint.
No continuous-event derivative, surrogate spike, or native event kernel is
substituted in the training objective.
"""

import hashlib
from pathlib import Path
import sys
import time

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from smooth_receiver import SmoothNoisyFlow
from causal_network import base_module


class StudyBudgetExpired(RuntimeError):
    pass


class EventTask:
    def __init__(self, protocol, started):
        self.protocol, self.started = protocol, started
        self.flow = SmoothNoisyFlow(protocol["graph"], protocol["message_noise"])
        self.calls = self.derivative_steps = self.primal_steps = self.continuous_rhs_calls = 0
        self.checked_stage_vectors = 0
        self.maximum_event_adjoint_error = 0.
        self.stage_minimum, self.stage_maximum = np.full(4, np.inf), np.full(4, -np.inf)
        reference = protocol["initial_state_policy"]
        theta = self.theta(0.)
        prepared = self.flow.base.boundary(np.array([reference["z"]]), theta[:3])[0]
        channels = base_module.field.channels_numpy(prepared, np.array([reference["margin"]]))
        self.physical_initial = np.array([
            reference["margin"]+prepared["b"][0], 1.62*channels[0, 2],
            reference["z"], reference["w"]], dtype=np.float64)
        self.reference_boundary = float(prepared["b"][0])
        self.reference_risk = float(channels[0, 2])

    def theta(self, gain):
        fixed = self.protocol["fixed_parameters"]
        return np.array([gain, fixed["eta"], fixed["amplitude"], fixed["ratio"]], dtype=np.float64)

    def check_budget(self):
        if time.perf_counter()-self.started > self.protocol["cooperative_study_seconds"]:
            raise StudyBudgetExpired("frozen cooperative study budget expired")

    def initial(self, gain):
        theta = self.theta(gain)
        state = self.physical_initial.copy()
        b = self.flow.base.boundary(state[2::4], theta[:3])[0]["b"][0]
        state[0] -= b
        self.flow.validate(state, theta)
        return state

    def initial_record(self):
        return {"physical_a_h_z_w": self.physical_initial.tolist(),
                "reference_boundary": self.reference_boundary, "reference_risk": self.reference_risk,
                "decoded_x_h_z_w": self.initial(0.).tolist(),
                "generated_once_without_teacher_gain": True,
                "gain_initial_state_derivative": [0., 0., 0., 0.]}

    def rollout(self, gain, drive, derivatives=False):
        self.check_budget()
        began = time.perf_counter()
        self.calls += 1
        call_number = self.calls
        theta, state = self.theta(gain), self.initial(gain)
        dt = self.protocol["dt"]
        tape, sensitivity = [], np.zeros(4)
        stages_sha = hashlib.sha256()
        inverse_before = self.flow.inverse_evaluations
        for index in range(self.protocol["maximum_steps"]):
            if index % 32 == 0:
                self.check_budget()
            previous, previous_sensitivity = state.copy(), sensitivity.copy()
            state, a, b, internal = self.flow.step(state, theta, dt, drive=drive, derivatives=derivatives)
            stack = np.stack(internal)
            self.stage_minimum = np.minimum(self.stage_minimum, stack.min(axis=0))
            self.stage_maximum = np.maximum(self.stage_maximum, stack.max(axis=0))
            self.checked_stage_vectors += len(internal)
            stages_sha.update(stack.tobytes())
            if derivatives:
                self.derivative_steps += 1
                tape.append((a, b[:, 0]))
                sensitivity = a@sensitivity+b[:, 0]
            else:
                self.primal_steps += 1
            if previous[0] > 0 and state[0] <= 0:
                gap = previous[0]-state[0]
                fraction = previous[0]/gap
                interpolated = previous+fraction*(state-previous)
                velocities = [float(self.flow.rhs(y, theta, drive)[0]) for y in
                              (previous, interpolated, state)]
                slope = float(-gap/dt)
                transverse = max(velocities+[slope]) <= -self.protocol["minimum_downward_speed"]
                interior = (self.protocol["minimum_endpoint_fraction"] < fraction
                            < 1-self.protocol["minimum_endpoint_fraction"])
                result = {
                    "call": call_number, "gain": float(gain), "drive": float(drive),
                    "event_found": True, "qualified": bool(transverse and interior),
                    "left_step": index, "right_step": index+1,
                    "event_time": float(index*dt+dt*fraction), "fraction": float(fraction),
                    "left_state": previous.tolist(), "right_state": state.tolist(),
                    "interpolated_state": interpolated.tolist(), "segment_margin_velocity": slope,
                    "actual_left_interpolated_right_margin_velocities": velocities,
                    "transverse_speed_pass": bool(transverse), "strict_endpoint_interior": bool(interior),
                    "actual_steps": index+1, "derivative_program": bool(derivatives),
                    "actual_stage_sha256": stages_sha.hexdigest(),
                    "actual_inverse_evaluations": self.flow.inverse_evaluations-inverse_before,
                    "elapsed_seconds": time.perf_counter()-began}
                if derivatives:
                    left_coefficient = dt*(-state[0])/gap**2
                    right_coefficient = dt*previous[0]/gap**2
                    adjoint = np.array([right_coefficient, 0., 0., 0.])
                    gain_gradient = 0.
                    for step in range(len(tape)-1, -1, -1):
                        step_a, step_b = tape[step]
                        gain_gradient += float(adjoint@step_b)
                        adjoint = step_a.T@adjoint
                        if step == index:
                            adjoint[0] += left_coefficient
                    forward = (left_coefficient*previous_sensitivity[0]
                               +right_coefficient*sensitivity[0])
                    if not np.isfinite([forward, gain_gradient]).all():
                        raise ValueError("nonfinite actual discrete event derivative")
                    error = float(abs(forward-gain_gradient))
                    self.maximum_event_adjoint_error = max(self.maximum_event_adjoint_error, error)
                    result.update(
                        endpoint_time_coefficients=[float(left_coefficient), float(right_coefficient)],
                        event_gain_gradient_adjoint=float(gain_gradient),
                        event_gain_gradient_forward=float(forward),
                        forward_adjoint_absolute_error=error,
                        event_gradient_consistency_pass=bool(error <= self.protocol["gradient_check"]["adjoint_forward_absolute_tolerance"]),
                        initial_margin_coordinate_gradient=adjoint.tolist(),
                        event_derivative_scope="Local fixed first-crossing segment; gain-only physical initial chain is zero.")
                return result
        return {"call": call_number, "gain": float(gain), "drive": float(drive),
                "event_found": False, "qualified": False, "event_time": None,
                "reason": "no first downward endpoint crossing within frozen horizon",
                "actual_steps": self.protocol["maximum_steps"], "derivative_program": bool(derivatives),
                "last_state": state.tolist(), "actual_stage_sha256": stages_sha.hexdigest(),
                "actual_inverse_evaluations": self.flow.inverse_evaluations-inverse_before,
                "elapsed_seconds": time.perf_counter()-began}

    def counters(self):
        return {"discrete_rollouts": self.calls, "actual_derivative_steps": self.derivative_steps,
                "actual_primal_steps": self.primal_steps, "continuous_rhs_calls": self.continuous_rhs_calls,
                "actual_internal_stage_vectors_checked": self.checked_stage_vectors,
                "actual_inverse_evaluations": self.flow.inverse_evaluations,
                "actual_newton_iterations": 6*self.flow.inverse_evaluations,
                "maximum_event_adjoint_forward_error": self.maximum_event_adjoint_error,
                "stage_state_minimum": self.stage_minimum.tolist(),
                "stage_state_maximum": self.stage_maximum.tolist(),
                "maximum_inverse_residual": self.flow.max_visited_inverse_residual}


def aggregate(events, target_times, derivatives):
    if (not all(event["qualified"] for event in events)
            or derivatives and not all(event.get("event_gradient_consistency_pass", False) for event in events)):
        return {"valid": False, "events": events, "loss": None, "gradient": None}
    difference = np.array([event["event_time"] for event in events])-np.asarray(target_times)
    result = {"valid": True, "events": events, "loss": float(.5*np.mean(difference**2)),
              "rmse": float(np.sqrt(np.mean(difference**2))), "time_errors": difference.tolist()}
    if derivatives:
        slopes = np.array([event["event_gain_gradient_adjoint"] for event in events])
        result["gradient"] = float(np.mean(difference*slopes))
    return result


def objective(task, gain, drives, targets, derivatives):
    return aggregate([task.rollout(gain, drive, derivatives) for drive in drives], targets, derivatives)


def event_gradient_check(task, gain, drive):
    spec = task.protocol["gradient_check"]
    center = task.rollout(gain, drive, True)
    points = [task.rollout(gain+multiple*spec["step"], drive, False) for multiple in (-2, -1, 1, 2)]
    valid = center["qualified"] and all(point["qualified"] for point in points)
    same_segment = valid and all(point["left_step"] == center["left_step"] for point in points)
    derivative, error = None, None
    if same_segment:
        times = [point["event_time"] for point in points]
        derivative = (times[0]-8*times[1]+8*times[2]-times[3])/(12*spec["step"])
        error = abs(derivative-center["event_gain_gradient_adjoint"])
    checks = {"all_events_qualified": bool(valid), "all_fd_points_same_first_segment": bool(same_segment),
              "adjoint_vs_forward": bool(valid and center["forward_adjoint_absolute_error"] <= spec["adjoint_forward_absolute_tolerance"]),
              "adjoint_vs_fourth_order_fd": bool(error is not None and error <= spec["event_gradient_absolute_tolerance"])}
    return {"gain": gain, "drive": drive, "center": center, "perturbations": points,
            "fourth_order_derivative": derivative, "absolute_error": error,
            "checks": checks, "pass": bool(all(checks.values()))}
