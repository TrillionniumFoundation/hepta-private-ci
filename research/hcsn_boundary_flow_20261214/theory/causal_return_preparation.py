"""Frozen pointwise preparation for a future rigorous four-state return map.

This is not an interval flow, an existence proof, or a neighborhood bound.
It fixes one already saved far-family orbit and differentiates its return.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.integrate import solve_ivp
from scipy.linalg import eigvalsh, solve_discrete_lyapunov


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/"learning"))
from independent_review import IndependentField
from causal_network import AugmentedFlow


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class ReturnField:
    def __init__(self, theta, drive):
        self.theta, self.drive = np.asarray(theta), drive
        self.reference = IndependentField(ROOT/"reference/liquidity_field_table_v1.json", [[0.]], 4.)
        self.calls = 0
        self.minimum, self.maximum = np.full(4, np.inf), np.full(4, -np.inf)

    def value_jacobian(self, state):
        self.calls += 1
        self.minimum = np.minimum(self.minimum, state)
        self.maximum = np.maximum(self.maximum, state)
        gain, eta, amplitude, ratio = self.theta
        neural, j3, _ = self.reference.evaluate(state[:3], self.theta[:3], self.drive)
        x, h, z, w = state
        value = np.r_[neural, eta*ratio*(z-w)]
        value[0] += gain*(ratio*z+(1-ratio)*w)/2
        jacobian = np.zeros((4, 4))
        jacobian[:3, :3] = j3
        jacobian[0, 2] += gain*ratio/2
        jacobian[0, 3] += gain*(1-ratio)/2
        jacobian[3, 2], jacobian[3, 3] = eta*ratio, -eta*ratio
        return value, jacobian


def integrate(initial, protocol, variational, refined=False):
    field = ReturnField(protocol["theta"], protocol["constant_drive"])
    def rhs(t, vector):
        f, j = field.value_jacobian(vector[:4])
        if variational:
            return np.r_[f, (j@vector[4:].reshape(4, 4)).ravel()]
        return f
    def downward(t, vector):
        return vector[0]
    downward.direction = -1
    def lower(t, vector):
        return vector[0]+.12
    def upper(t, vector):
        return vector[0]-.2
    def zero(t, vector):
        return vector[0]
    y0 = np.r_[initial, np.eye(4).ravel()] if variational else initial
    solver = protocol["refined_solver" if refined else "solver"]
    solution = solve_ivp(rhs, (0., protocol["maximum_return_search_time"]), y0,
                         events=(downward, lower, upper, zero), dense_output=True, **solver)
    if not solution.success:
        raise RuntimeError(solution.message)
    candidates = [float(t) for t in solution.t_events[0] if t > protocol["initial_event_exclusion_time"]]
    if not candidates:
        raise ValueError("fixed return search found no subsequent downward crossing")
    period = candidates[0]
    returned = solution.sol(period)
    f0, j0 = field.value_jacobian(initial)
    f1, _ = field.value_jacobian(returned[:4])
    result = {"return_time": period, "return_state": returned[:4],
              "return_residual": returned[1:4]-initial[1:4],
              "return_margin_velocity": float(f1[0]), "start_margin_velocity": float(f0[0]),
              "solver": solver, "rhs_calls": field.calls,
              "visited_minimum": field.minimum, "visited_maximum": field.maximum,
              "seam_events": {name: [float(t) for t in events if 0 < t <= period]
                              for name, events in zip(("down_zero", "minus_point12", "point2", "zero_both"), solution.t_events)}}
    if variational:
        phi = returned[4:].reshape(4, 4)
        projector = np.eye(4)-np.outer(f1, np.array([1., 0., 0., 0.]))/f1[0]
        derivative = (projector@phi)[1:, 1:]
        time_derivative = -phi[0, 1:]/f1[0]
        times = np.linspace(0., period, protocol["conditioning_sample_count"])
        samples = solution.sol(times)
        phi_samples = samples[4:].T.reshape(-1, 4, 4)
        logarithmic_norm = []
        jacobian_norm = []
        for state in samples[:4].T:
            _, j = field.value_jacobian(state)
            logarithmic_norm.append(float(np.max(np.linalg.eigvalsh((j+j.T)/2))))
            jacobian_norm.append(float(np.linalg.norm(j, 2)))
        result.update(
            flow_derivative=phi, section_return_derivative=derivative,
            return_time_derivative=time_derivative, event_projector=projector,
            neutral_flow_identity_error=float(np.max(np.abs(phi@f0-f1))),
            sampled_maximum_flow_derivative_norm_2=float(max(np.linalg.norm(m, 2) for m in phi_samples)),
            sampled_maximum_jacobian_norm_2=float(max(jacobian_norm)),
            sampled_maximum_logarithmic_norm_2=float(max(logarithmic_norm)),
            sampled_logarithmic_norm_integral=float(np.trapezoid(logarithmic_norm, times)),
            sample_bounds_are_rigorous=False,
        )
    return result


def serializable(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serializable(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh result path required")
    protocol_path = HERE/"causal_return_preparation_protocol.json"
    protocol = json.loads(protocol_path.read_text())
    for name, expected in protocol["sources"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("frozen input source changed: "+name)
    began, cpu_began = time.perf_counter(), time.process_time()
    seed = json.loads((ROOT/protocol["seed_path"]).read_text())
    event = [e for e in seed["summary"]["events"]["spike_down"] if e["qualified_transverse"]][-1]
    initial = np.array(event["state"])
    initial[0] = 0.
    ordinary = integrate(initial, protocol, True)
    refined = integrate(initial, protocol, True, True)
    derivative = ordinary["section_return_derivative"]
    steps = np.array(protocol["finite_difference_steps"])
    fd = np.empty((3, 3))
    fd_records = []
    for coordinate, step in enumerate(steps):
        returns = []
        for multiple in [-2, -1, 1, 2]:
            point = initial.copy()
            point[coordinate+1] += multiple*step
            row = integrate(point, protocol, False)
            returns.append(row["return_state"][1:])
            fd_records.append({"coordinate": coordinate+1, "multiple": multiple,
                               "return_time": row["return_time"], "return_state": row["return_state"],
                               "rhs_calls": row["rhs_calls"]})
        fd[:, coordinate] = (returns[0]-8*returns[1]+8*returns[2]-returns[3])/(12*step)
    eigenvalues = np.linalg.eigvals(derivative)
    radius = float(np.max(np.abs(eigenvalues)))
    conditioning = {"point_spectral_radius": radius,
                    "point_eigenvalues_real": eigenvalues.real, "point_eigenvalues_imag": eigenvalues.imag,
                    "point_operator_norm_inf": float(np.linalg.norm(derivative, np.inf)),
                    "point_operator_norm_2": float(np.linalg.norm(derivative, 2)),
                    "point_I_minus_DP_condition_2": float(np.linalg.cond(np.eye(3)-derivative)),
                    "point_event_projector_norm_2": float(np.linalg.norm(ordinary["event_projector"], 2))}
    if radius < 1:
        q = solve_discrete_lyapunov(derivative.T, np.eye(3))
        q = (q+q.T)/2
        q_eigenvalues = np.linalg.eigvalsh(q)
        conditioning.update(lyapunov_matrix=q, lyapunov_eigenvalues=q_eigenvalues,
                            lyapunov_equation_residual=float(np.max(np.abs(q-derivative.T@q@derivative-np.eye(3)))))
        if q_eigenvalues[0] > 0:
            conditioning["point_weighted_operator_norm"] = float(np.sqrt(max(0., eigvalsh(derivative.T@q@derivative, q)[-1])))
            conditioning["weight_condition_2"] = float(q_eigenvalues[-1]/q_eigenvalues[0])
    candidate = AugmentedFlow([[1.]])
    _, candidate_j, _ = candidate.local_derivatives(initial, np.array(protocol["theta"]), protocol["constant_drive"])
    _, independent_j = ReturnField(protocol["theta"], protocol["constant_drive"]).value_jacobian(initial)
    differences = {
        "local_analytic_jacobian": float(np.max(np.abs(candidate_j-independent_j))),
        "return_derivative_vs_fourth_order_fd": float(np.max(np.abs(derivative-fd))),
        "return_derivative_vs_refined": float(np.max(np.abs(derivative-refined["section_return_derivative"]))),
        "return_state_vs_refined": float(np.max(np.abs(ordinary["return_state"]-refined["return_state"]))),
        "return_residual_inf": float(np.max(np.abs(ordinary["return_residual"]))),
        "neutral_flow_identity": ordinary["neutral_flow_identity_error"],
    }
    checks = {name: difference <= protocol["numerical_budgets"][name] for name, difference in differences.items()}
    checks["qualified_transverse_return"] = -ordinary["return_margin_velocity"] >= protocol["minimum_downward_return_speed"]
    result = {"schema": "hcsn-four-state-point-return-preparation-v1",
              "protocol_sha256": sha(protocol_path), "probe_sha256": sha(__file__),
              "seed_source_event": event, "initial_section_state": initial,
              "theta": protocol["theta"], "drive": protocol["constant_drive"],
              "ordinary": ordinary, "refined": refined, "fourth_order_fd": fd,
              "fd_records": fd_records, "conditioning": conditioning,
              "differences": differences, "checks": checks, "numerical_checks_pass": all(checks.values()),
              "wallclock_seconds": time.perf_counter()-began, "cpu_process_seconds": time.process_time()-cpu_began,
              "interval_flow_or_neighborhood_bound": False, "periodic_orbit_existence_proven": False,
              "scope": "Pointwise numerical return derivative and conditioning for one frozen far-family orbit. No parameter search, interval derivative enclosure, nonlinear ball contraction, or periodic existence proof."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(serializable(result), handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(serializable({key: result[key] for key in
                                  ("numerical_checks_pass", "differences", "conditioning", "wallclock_seconds")}), indent=2))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
