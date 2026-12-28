"""Frozen end-to-end qualification of the separate causal-wire network."""

import argparse
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import time
import traceback

import numpy as np
from numpy.polynomial.chebyshev import chebder, chebval
from scipy.integrate import solve_ivp


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROTOCOL_PATH = HERE / "causal_network_protocol.json"
SPEC = importlib.util.spec_from_file_location("hcsn_causal_network", ROOT / "causal_network.py")
network = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(network)


def independent_rhs(state, theta, drive, graph, static):
    """Independent assembly of the exact clean calibrated four-state field."""
    gain, eta, amplitude, ratio = theta
    x, h, z, w = state[0::4], state[1::4], state[2::4], state[3::4]
    liquidity = static["mid"] + amplitude * np.tanh(z)
    prepared = network.base_module.field.condition_numpy(static, liquidity)
    _, equity, risk = np.moveaxis(
        network.base_module.field.channels_numpy(prepared, x), -1, 0
    )
    scaled = (liquidity - static["mid"]) / static["half"]
    beta_ell = chebval(scaled, chebder(static["matrix"][:, 0]) / static["half"])
    beta_z = amplitude * (1 - np.tanh(z) ** 2) * beta_ell

    def transition(t):
        return np.where(
            t.real <= 0, 0, np.where(t.real >= 1, 1, 3 * t * t - 2 * t * t * t)
        )

    restoring = 4 * (
        transition((-.12 - x) / (-.12 - (-1.0)))
        - transition((x - .20) / (.3 - .20))
    )
    decoded = ratio * z / 2 + (1 - ratio) * w / 2
    incoming = drive + gain * (graph @ decoded)
    dz = eta * (2 * x - z)
    dx = (
        -(1 + .25 * equity / (1 + equity)) * (x - .05)
        - 1.62 * risk + h + incoming - beta_z * dz + restoring
    )
    dh = .03 * (1.62 * risk - h)
    dw = eta * ratio * (z - w)
    return np.stack((dx, dh, dz, dw), axis=-1).reshape(state.shape)


def independent_jacobians(state, theta, drive, graph, static):
    epsilon = 1e-28
    columns = []
    for index in range(state.size + theta.size):
        trial_state = state.astype(np.complex128)
        trial_theta = theta.astype(np.complex128)
        if index < state.size:
            trial_state[index] += 1j * epsilon
        else:
            trial_theta[index - state.size] += 1j * epsilon
        columns.append(
            independent_rhs(trial_state, trial_theta, drive, graph, static).imag / epsilon
        )
    matrix = np.stack(columns, axis=1)
    return matrix[:, :state.size], matrix[:, state.size:]


def simulate(flow, initial, theta, step, schedule, keep_states=True):
    state = initial.copy()
    history = [state.copy()] if keep_states else None
    lower = np.full(4, np.inf)
    upper = np.full(4, -np.inf)
    maximum_excursion = 0.0
    evaluated_stages = 0
    for segment in schedule:
        count_float = (segment["end"] - segment["start"]) / step
        count = int(round(count_float))
        if count != count_float:
            raise ValueError("fixed input switching time must fall on the integration grid")
        drive = np.asarray(segment["value"], dtype=np.float64)
        for _ in range(count):
            state, _, _, stages = flow.step(state, theta, step, drive)
            all_states = np.stack(stages).reshape(-1, 4)
            lower = np.minimum(lower, all_states.min(axis=0))
            upper = np.maximum(upper, all_states.max(axis=0))
            excursion = max(
                float(np.max(network.STATE_LOW - all_states)),
                float(np.max(all_states - network.STATE_HIGH)), 0.0
            )
            maximum_excursion = max(maximum_excursion, excursion)
            evaluated_stages += len(stages)
            if keep_states:
                history.append(state.copy())
    return state, (
        np.stack(history) if keep_states else None
    ), {
        "all_stage_coordinate_minimum": lower.tolist(),
        "all_stage_coordinate_maximum": upper.tolist(),
        "maximum_excursion": maximum_excursion,
        "evaluated_stage_vectors": evaluated_stages,
    }


def independent_trajectory(initial, theta, graph, static, protocol):
    times = np.arange(round(protocol["duration"] / protocol["step"]) + 1) * protocol["step"]
    states = np.empty((len(times), initial.size), dtype=np.float64)
    states[0] = initial
    state = initial.copy()
    segments = []
    settings = protocol["independent_reference"]
    for segment in protocol["held_drive_schedule"]:
        drive = np.asarray(segment["value"], dtype=np.float64)
        solution = solve_ivp(
            lambda _, value: independent_rhs(value, theta, drive, graph, static),
            (segment["start"], segment["end"]), state,
            method=settings["method"], rtol=settings["relative_tolerance"],
            atol=settings["absolute_tolerance"], max_step=settings["max_step"],
            dense_output=True,
        )
        if not solution.success:
            raise RuntimeError(solution.message)
        selected = (times > segment["start"]) & (times <= segment["end"])
        states[selected] = solution.sol(times[selected]).T
        state = solution.y[:, -1].copy()
        segments.append({
            "start": segment["start"], "end": segment["end"],
            "evaluations": solution.nfev, "accepted_time_points": len(solution.t),
            "success": bool(solution.success),
        })
    return states, segments


def gradient_check(flow, initial, theta, protocol):
    config = protocol["gradients"]
    step = protocol["step"]
    count = round(config["duration"] / step)
    drive = np.asarray(protocol["held_drive_schedule"][0]["value"], dtype=np.float64)
    state = initial.copy()
    state_chain = np.eye(state.size)
    parameter_chain = np.zeros((state.size, theta.size), dtype=np.float64)
    for _ in range(count):
        state, jacobian, parameters, _ = flow.step(
            state, theta, step, drive, derivatives=True
        )
        state_chain = jacobian @ state_chain
        parameter_chain = jacobian @ parameter_chain + parameters
    terminal_state, terminal_parameter = flow.terminal_derivatives(state, theta)
    state_gradient = state_chain.T @ terminal_state
    parameter_gradient = parameter_chain.T @ terminal_state + terminal_parameter

    def loss_at(start, parameters):
        current = start.copy()
        for _ in range(count):
            current = flow.step(current, parameters, step, drive)[0]
        return float(flow.terminal_loss(current, parameters))

    state_fd = np.empty(initial.size)
    for index in range(initial.size):
        delta = np.zeros(initial.size)
        delta[index] = config["state_difference_step"]
        state_fd[index] = (
            loss_at(initial + delta, theta) - loss_at(initial - delta, theta)
        ) / (2 * delta[index])
    parameter_fd = np.empty(theta.size)
    for index, size in enumerate(config["parameter_difference_steps"]):
        delta = np.zeros(theta.size)
        delta[index] = size
        parameter_fd[index] = (
            loss_at(initial, theta + delta) - loss_at(initial, theta - delta)
        ) / (2 * size)
    parameter_error = np.abs(parameter_gradient - parameter_fd)
    return {
        "steps": count,
        "duration": count * step,
        "terminal_loss": float(flow.terminal_loss(state, theta)),
        "initial_state_gradient": state_gradient.tolist(),
        "initial_state_finite_difference": state_fd.tolist(),
        "parameter_gradient": parameter_gradient.tolist(),
        "parameter_finite_difference": parameter_fd.tolist(),
        "state_gradient_max_error": float(np.max(np.abs(state_gradient - state_fd))),
        "parameter_gradient_max_error": float(np.max(parameter_error)),
        "parameter_gradient_scaled_error": float(
            np.max(parameter_error / np.maximum(1.0, np.abs(parameter_fd)))
        ),
        "terminal_direct_parameter_gradient": terminal_parameter.tolist(),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE / "causal_network_v1.json")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("use a fresh output path; retained executions are not overwritten")
    started = time.perf_counter()
    protocol = json.loads(PROTOCOL_PATH.read_text())
    for name, expected in protocol["dependency_sha256"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("frozen dependency mismatch: " + name)
    initial = np.asarray(protocol["initial_cell_states"], dtype=np.float64).ravel()
    drive = np.asarray(protocol["held_drive_schedule"][0]["value"], dtype=np.float64)
    corner_bits = np.array(list(itertools.product((0, 1), repeat=4)), dtype=np.int64)
    corner_values = np.where(corner_bits, network.STATE_HIGH, network.STATE_LOW)
    corner_states = np.concatenate(
        [np.roll(corner_values, shift=3 * index, axis=0) for index in range(4)], axis=1
    )
    records = []
    for case in protocol["cases"]:
        case_started = time.perf_counter()
        graph = np.asarray(case["graph"], dtype=np.float64)
        theta = np.asarray(case["theta"], dtype=np.float64)
        flow = network.AugmentedFlow(graph)
        corner_results = []
        for parameters in protocol["domain_checks"]["corner_parameters"]:
            _, _, _, stages = flow.step(
                corner_states, np.asarray(parameters, dtype=np.float64),
                protocol["step"], drive
            )
            all_corners = np.stack(stages).reshape(-1, 4)
            corner_results.append({
                "theta": parameters,
                "minimum": all_corners.min(axis=0).tolist(),
                "maximum": all_corners.max(axis=0).tolist(),
                "maximum_excursion": max(
                    float(np.max(network.STATE_LOW - all_corners)),
                    float(np.max(all_corners - network.STATE_HIGH)), 0.0
                ),
            })
        observed, local_state, local_parameter = flow.local_derivatives(initial, theta, drive)
        reference_rhs = independent_rhs(initial, theta, drive, graph, flow.base.static)
        reference_state, reference_parameter = independent_jacobians(
            initial, theta, drive, graph, flow.base.static
        )
        local_errors = {
            "independent_rhs_max_error": float(np.max(np.abs(observed - reference_rhs))),
            "local_state_jacobian_max_error": float(np.max(np.abs(local_state - reference_state))),
            "local_parameter_jacobian_max_error": float(
                np.max(np.abs(local_parameter - reference_parameter))
            ),
        }
        _, coarse, coarse_domain = simulate(
            flow, initial, theta, protocol["step"], protocol["held_drive_schedule"]
        )
        _, fine, fine_domain = simulate(
            flow, initial, theta, protocol["step"] / protocol["refinement_factor"],
            protocol["held_drive_schedule"]
        )
        reference, reference_segments = independent_trajectory(
            initial, theta, graph, flow.base.static, protocol
        )
        coarse_error = float(np.max(np.abs(coarse - reference)))
        fine_at_coarse = fine[::protocol["refinement_factor"]]
        fine_error = float(np.max(np.abs(fine_at_coarse - reference)))
        terminal_error = float(np.max(np.abs(coarse[-1] - reference[-1])))
        gradients = gradient_check(flow, initial, theta, protocol)
        guards = {}
        trials = (
            ("receiver_ratio_above_3", initial, np.r_[theta[:3], 3.01], protocol["step"]),
            ("zero_amplitude", initial, np.array([theta[0], theta[1], 0., theta[3]]), protocol["step"]),
            ("receiver_state_outside_domain", initial + np.eye(1, initial.size, 3)[0], theta, protocol["step"]),
            ("step_above_bound", initial, theta, protocol["step"] * 2),
        )
        for name, trial_state, trial_theta, step in trials:
            try:
                flow.step(trial_state, trial_theta, step, drive)
            except ValueError:
                guards[name] = True
            else:
                guards[name] = False
        budgets = protocol["budgets"]
        checks = {
            "all_corner_stages_in_domain": all(
                entry["maximum_excursion"] <= protocol["domain_checks"]["maximum_excursion"]
                for entry in corner_results
            ),
            "all_coarse_and_fine_stages_in_domain": max(
                coarse_domain["maximum_excursion"], fine_domain["maximum_excursion"]
            ) <= protocol["domain_checks"]["maximum_excursion"],
            "visited_inverse_z_max_error": flow.max_visited_inverse_error
                <= budgets["visited_inverse_z_max_error"],
            **{key: value <= budgets[key] for key, value in local_errors.items()},
            "trajectory_max_error": coarse_error <= budgets["trajectory_max_error"],
            "terminal_max_error": terminal_error <= budgets["terminal_max_error"],
            "half_step_error_ratio": fine_error / coarse_error <= budgets["half_step_error_ratio"],
            "state_gradient_max_error": gradients["state_gradient_max_error"]
                <= budgets["state_gradient_max_error"],
            "parameter_gradient_max_error": gradients["parameter_gradient_max_error"]
                <= budgets["parameter_gradient_max_error"],
            "parameter_gradient_scaled_error": gradients["parameter_gradient_scaled_error"]
                <= budgets["parameter_gradient_scaled_error"],
            "all_predeclared_guards": all(guards.values()),
        }
        records.append({
            "name": case["name"], "graph": case["graph"], "theta": case["theta"],
            "corner_results": corner_results, "local_errors": local_errors,
            "coarse_domain": coarse_domain, "fine_domain": fine_domain,
            "independent_reference_segments": reference_segments,
            "trajectory_max_error": coarse_error,
            "half_step_trajectory_max_error": fine_error,
            "half_step_error_ratio": fine_error / coarse_error,
            "terminal_max_error": terminal_error,
            "initial_receiver_mismatch": (initial[3::4] - initial[2::4]).tolist(),
            "final_state": coarse[-1].tolist(),
            "inverse_evaluations": flow.inverse_evaluations,
            "max_visited_inverse_z_error": flow.max_visited_inverse_error,
            "max_visited_decoded_output_abs": flow.max_visited_decoded_output,
            "gradients": gradients, "guards": guards,
            "checks": {key: bool(value) for key, value in checks.items()},
            "pass": bool(all(checks.values())),
            "sampled_states": {
                "stride": 128,
                "times": (np.arange(0, len(coarse), 128) * protocol["step"]).tolist(),
                "coarse": coarse[::128].tolist(), "reference": reference[::128].tolist(),
            },
            "elapsed_seconds": time.perf_counter() - case_started,
        })
        print(json.dumps({
            "case": case["name"], "pass": records[-1]["pass"],
            "trajectory_max_error": coarse_error, "half_step_max_error": fine_error,
            "gradient_state_max_error": gradients["state_gradient_max_error"],
            "gradient_parameter_max_error": gradients["parameter_gradient_max_error"],
            "checks": records[-1]["checks"],
        }), flush=True)
    result = {
        "schema": "hepta-hcsn-causal-augmented-network-result-v1",
        "protocol": protocol,
        "protocol_sha256": hashlib.sha256(PROTOCOL_PATH.read_bytes()).hexdigest(),
        "probe_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "sources": network.source_manifest(),
        "records": records,
        "pass": bool(all(row["pass"] for row in records)),
        "elapsed_seconds": time.perf_counter() - started,
        "device": "CPU",
        "scope": protocol["scope"],
    }
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({
        "pass": result["pass"], "elapsed_seconds": result["elapsed_seconds"],
        "output": str(args.output),
    }), flush=True)
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        attempt = 1
        while (HERE / f"causal_network_attempt_{attempt}_failure.json").exists():
            attempt += 1
        failure = {
            "exception": repr(error), "traceback": traceback.format_exc(),
            "protocol_sha256": hashlib.sha256(PROTOCOL_PATH.read_bytes()).hexdigest(),
            "probe_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "sources": network.source_manifest(),
            "claim": "Failed execution retained; no pass inferred.",
        }
        (HERE / f"causal_network_attempt_{attempt}_failure.json").write_text(
            json.dumps(failure, indent=2) + "\n"
        )
        raise
