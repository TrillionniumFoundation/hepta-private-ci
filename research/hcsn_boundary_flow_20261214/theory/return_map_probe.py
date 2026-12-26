"""Nominal return-map evidence for the same approximate nonzero-amplitude field."""

import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.integrate import solve_ivp
from scipy.linalg import solve_discrete_lyapunov


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from confinement import ConfinedFlow


def main():
    started = time.perf_counter()
    protocol_path = HERE/"return_map_protocol.json"
    protocol = json.loads(protocol_path.read_text())
    model = ConfinedFlow(protocol["graph"])
    theta = np.asarray(protocol["theta"], dtype=np.float64)
    options = {key: protocol[key] for key in ("method", "rtol", "atol", "max_step")}

    def advance(initial, variation=False, drive=0.0):
        def rhs(t, value):
            state = value[:3]
            if not variation:
                return model.rhs(state, theta, drive)
            f, j, p = model.local_derivatives(state, theta, drive)
            phi = value[3:12].reshape(3, 3)
            sensitivities = value[12:21].reshape(3, 3)
            forcing = np.column_stack((p[:, 1], p[:, 2], np.array([1.,0.,0.])))
            return np.concatenate((f, (j@phi).ravel(), (j@sensitivities+forcing).ravel()))

        def section(t, value):
            return value[0]-protocol["section_x"]

        section.direction, section.terminal = protocol["direction"], True
        start = (np.concatenate((initial, np.eye(3).ravel(), np.zeros(9)))
                 if variation else initial.copy())
        skip = protocol["skip_initial_time"]
        first = solve_ivp(rhs, (0, skip), start, dense_output=True, **options)
        second = solve_ivp(rhs, (skip, protocol["maximum_return_time"]), first.y[:, -1],
                           events=section, dense_output=True, **options)
        if not first.success or not second.success or len(second.t_events[0]) != 1:
            raise RuntimeError("positive section return not resolved")
        time_return = float(second.t_events[0][0])
        endpoint = second.y_events[0][0]

        def dense(t):
            t = np.asarray(t)
            if t.ndim == 0:
                return first.sol(t) if t < skip else second.sol(t)
            result = np.empty((len(start), len(t)))
            early = t < skip
            result[:, early] = first.sol(t[early])
            result[:, ~early] = second.sol(t[~early])
            return result

        return endpoint, time_return, dense

    initial = np.asarray(protocol["initial_margin_state"], dtype=np.float64)
    iterations = []
    for _ in range(protocol["section_iterations"]):
        endpoint, period, _ = advance(initial)
        iterations.append({"initial": initial.tolist(), "return": endpoint[:3].tolist(),
                           "return_time": period,
                           "section_change_l2": float(np.linalg.norm(endpoint[1:3]-initial[1:3]))})
        initial = endpoint[:3].copy()
        initial[0] = protocol["section_x"]
    endpoint, period, dense = advance(initial, variation=True)
    speed = model.rhs(endpoint[:3], theta)
    projection = np.eye(3)-np.outer(speed, np.array([1.,0.,0.]))/speed[0]
    returned_initial_derivative = projection@endpoint[3:12].reshape(3,3)
    matrix = returned_initial_derivative[1:,1:]
    parameter_derivative = (projection@endpoint[12:21].reshape(3,3))[1:,:]
    eigenvalues = np.linalg.eigvals(matrix)
    metric = solve_discrete_lyapunov(matrix.T, np.eye(2))
    metric_values, metric_vectors = np.linalg.eigh(metric)
    if min(metric_values) <= 0:
        raise RuntimeError("nominal Lyapunov metric is not positive")
    inverse_root = (metric_vectors/np.sqrt(metric_values))@metric_vectors.T
    contraction = float(np.sqrt(np.linalg.eigvalsh(
        inverse_root@matrix.T@metric@matrix@inverse_root).max()))
    finite_difference = np.zeros((2,2))
    for j in range(2):
        delta = np.zeros(3)
        delta[j+1] = protocol["finite_difference_step"]
        right, _, _ = advance(initial+delta)
        left, _, _ = advance(initial-delta)
        finite_difference[:,j] = (right[1:3]-left[1:3])/(2*protocol["finite_difference_step"])
    nominal_return = endpoint[1:3].copy()
    probes = []
    for radius in protocol["section_radius_probes"]:
        for j in range(2):
            for sign in (-1,1):
                change = np.zeros(2)
                change[j] = sign*radius/np.sqrt(metric[j,j])
                perturbed = initial.copy()
                perturbed[1:3] += change
                result, time_return, _ = advance(perturbed)
                output = result[1:3]-nominal_return
                ratio = np.sqrt(output@metric@output)/np.sqrt(change@metric@change)
                probes.append({"radius": radius, "axis": j, "sign": sign,
                               "return_time": time_return, "metric_ratio": float(ratio)})
    drives = []
    for drive in protocol["constant_input_probes"]:
        result, time_return, _ = advance(initial, drive=drive)
        delta = result[1:3]-nominal_return
        drives.append({"input": drive, "return_time": time_return,
                       "return_difference": delta.tolist(),
                       "metric_gain": float(np.sqrt(delta@metric@delta)/abs(drive))})
    times = np.linspace(0,period,protocol["sample_points"])
    trajectory = dense(times)[:3].T
    minimum, maximum = trajectory.min(axis=0), trajectory.max(axis=0)
    report = {
        "schema": "hepta-hcsn-same-table-return-map-result-v1",
        "protocol": protocol, "protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
        "sources": {"probe_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "confinement_sha256": hashlib.sha256((ROOT/"confinement.py").read_bytes()).hexdigest(),
                    "table_sha256": hashlib.sha256((ROOT/"reference/liquidity_field_table_v1.json").read_bytes()).hexdigest()},
        "iterations": iterations, "nominal_initial": initial.tolist(),
        "nominal_return": endpoint[:3].tolist(), "nominal_return_time": period,
        "return_section_speed": float(speed[0]),
        "section_fixed_point_residual_l2": float(np.linalg.norm(endpoint[1:3]-initial[1:3])),
        "poincare_jacobian": matrix.tolist(), "eigenvalues": [[float(v.real),float(v.imag)] for v in eigenvalues],
        "lyapunov_metric": metric.tolist(), "metric_norm_of_nominal_derivative": contraction,
        "return_parameter_derivative": parameter_derivative.tolist(),
        "finite_difference_matrix": finite_difference.tolist(),
        "jacobian_vs_finite_difference_max_error": float(np.max(abs(matrix-finite_difference))),
        "section_radius_probes": probes, "constant_input_probes": drives,
        "sampled_state_min": minimum.tolist(), "sampled_state_max": maximum.tolist(),
        "sampled_margin_core_clearance": float(min(minimum[0]+.12,.2-maximum[0])),
        "trajectory_sample": {"times": times[::8].tolist(), "states": trajectory[::8].tolist()},
        "validated_interval_contraction": False, "continuous_periodic_orbit_proven_by_this_run": False,
        "interpretation": "Nominal derivatives and finite probes motivate a tube calculation; they do not bound the derivative on a whole section ball or all bounded inputs.",
        "elapsed_seconds": time.perf_counter()-started, "device": "CPU"}
    (HERE/"return_map_v1.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({key: report[key] for key in (
        "nominal_return_time", "return_section_speed", "section_fixed_point_residual_l2",
        "poincare_jacobian", "eigenvalues", "metric_norm_of_nominal_derivative",
        "return_parameter_derivative", "jacobian_vs_finite_difference_max_error",
        "sampled_margin_core_clearance", "elapsed_seconds")}, indent=2))


if __name__ == "__main__":
    main()
