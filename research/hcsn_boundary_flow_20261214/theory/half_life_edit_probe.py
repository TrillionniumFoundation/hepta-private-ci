"""Frozen direct-edit check: analytic clamped modes and actual static RHS."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import time
import traceback

import numpy as np
from scipy.optimize import brentq


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROTOCOL = HERE / "half_life_edit_protocol.json"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


network = load_module("half_life_causal_network", ROOT / "causal_network.py")
editor = load_module("half_life_direct_editor", ROOT / "half_life_edit.py")


def scalar_equilibrium_function(flow, margin, theta):
    x = np.atleast_1d(np.asarray(margin, dtype=np.float64))
    prepared = flow.base.boundary(2 * x, theta[:3])[0]
    _, equity, _ = np.moveaxis(
        network.base_module.field.channels_numpy(prepared, x), -1, 0
    )
    value = (
        (1 + .25 * equity / (1 + equity)) * (x - .05)
        - network.base_module.restoring(x, 4.0)
    )
    return value


def static_point(flow, theta, drive, protocol):
    settings = protocol["static_solver"]
    margin = np.full(flow.cells, settings["initial_margin"], dtype=np.float64)
    converged = False
    for iteration in range(settings["maximum_iterations"]):
        right = drive + theta[0] * (flow.graph @ margin)
        next_margin = np.array([
            brentq(
                lambda x: scalar_equilibrium_function(flow, x, theta)[0] - target,
                -1.0, .3, xtol=settings["scalar_xtol"], rtol=settings["scalar_rtol"]
            ) for target in right
        ])
        change = float(np.max(np.abs(next_margin - margin)))
        margin = next_margin
        if change <= settings["step_stop_tolerance"]:
            converged = True
            break
    residual = (
        scalar_equilibrium_function(flow, margin, theta)
        - drive - theta[0] * (flow.graph @ margin)
    )
    z = 2 * margin
    prepared = flow.base.boundary(z, theta[:3])[0]
    risk = network.base_module.field.channels_numpy(prepared, margin)[:, 2]
    state = np.stack((margin, 1.62 * risk, z, z), axis=-1).ravel()
    flow.validate(state, theta)
    return state, {
        "input": drive.tolist(), "converged": converged,
        "inverse_iterations": iteration + 1,
        "last_margin_iteration_change": change,
        "static_equation_residual_max_abs": float(np.max(np.abs(residual))),
        "state": state.tolist(),
        "source_full_rhs_max_abs": float(np.max(np.abs(flow.rhs(state, theta, drive)))),
        "numeric_root_scope": "finite floating-point root and RHS check; all-input equality is proved separately",
    }


def clamped_modes(flow, theta, target, protocol):
    config = protocol["clamps"]
    eta, alpha = theta[1], theta[1] * theta[3]
    count = flow.cells
    clamp_x = config["margin_for_z"]
    initial_z = config["initial_z"]
    z_equilibrium = 2 * clamp_x
    z_rhs_error = 0.0
    z_half_error = None
    z_records = []
    for multiple in config["sample_half_life_multipliers"]:
        t = multiple * target["tau_z"]
        z = z_equilibrium + (initial_z - z_equilibrium) * np.exp(-eta * t)
        state = np.tile([
            clamp_x, config["recovery_state"], z, config["z_probe_receiver_state"]
        ], count).astype(np.float64)
        actual = flow.rhs(state, theta)[2::4]
        expected = -eta * (initial_z - z_equilibrium) * np.exp(-eta * t)
        z_rhs_error = max(z_rhs_error, float(np.max(np.abs(actual - expected))))
        relative_remaining = float((z - z_equilibrium) / (initial_z - z_equilibrium))
        if multiple == 1:
            z_half_error = abs(relative_remaining - .5)
        z_records.append({
            "half_life_multiple": multiple, "time": t,
            "remaining_fraction": relative_remaining,
        })

    sender_z = config["sender_z_for_w"]
    initial_w = config["initial_w"]
    clamp_state = np.tile([
        sender_z / 2, config["recovery_state"], sender_z, initial_w
    ], count).astype(np.float64)
    received = flow.wire(clamp_state, theta)[1]
    w_rhs_error, w_half_error = 0.0, None
    w_records = []
    for multiple in config["sample_half_life_multipliers"]:
        t = multiple * target["tau_w"]
        w = received + (initial_w - received) * np.exp(-alpha * t)
        state = clamp_state.copy()
        state[3::4] = w
        actual = flow.rhs(state, theta)[3::4]
        expected = -alpha * (initial_w - received) * np.exp(-alpha * t)
        w_rhs_error = max(w_rhs_error, float(np.max(np.abs(actual - expected))))
        remaining = (w - received) / (initial_w - received)
        if multiple == 1:
            w_half_error = float(np.max(np.abs(remaining - .5)))
        w_records.append({
            "half_life_multiple": multiple, "time": t,
            "remaining_fraction": remaining.tolist(),
        })
    return {
        "z_half_fraction_error": z_half_error,
        "w_half_fraction_error": w_half_error,
        "actual_z_component_rhs_max_error": z_rhs_error,
        "actual_w_component_rhs_max_error": w_rhs_error,
        "actual_constant_decoded_input_for_w": received.tolist(),
        "z_mode": z_records, "w_mode": w_records,
        "scope": "separate external clamps; these are not full feedback-network trajectories",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE / "half_life_edit_v1.json")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("a fresh result path is required")
    started = time.perf_counter()
    protocol = json.loads(PROTOCOL.read_text())
    for name, expected in protocol["dependency_sha256"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("frozen dependency changed: " + name)
    budgets = protocol["budgets"]
    networks = []
    for case in protocol["networks"]:
        flow = network.AugmentedFlow(case["graph"])
        original = np.array(case["source_theta"], dtype=np.float64)
        source_bytes = original.tobytes()
        roots = []
        for panel in protocol["constant_input_panels"]:
            state, record = static_point(
                flow, original, np.array(panel, dtype=np.float64), protocol
            )
            roots.append((state, record))
        edits = []
        for target in protocol["legal_targets"]:
            edited = editor.edit_half_lives(original, target["tau_z"], target["tau_w"])
            realized = editor.realized_half_lives(edited)
            relative_error = max(
                abs(realized[0] - target["tau_z"]) / target["tau_z"],
                abs(realized[1] - target["tau_w"]) / target["tau_w"]
            )
            mode = clamped_modes(flow, edited, target, protocol)
            static_checks = []
            for state, point in roots:
                drive = np.array(point["input"], dtype=np.float64)
                static_checks.append({
                    "input": point["input"],
                    "edited_full_rhs_max_abs": float(
                        np.max(np.abs(flow.rhs(state, edited, drive)))
                    ),
                })
            unchanged = float(np.max(np.abs(edited[[0, 2]] - original[[0, 2]])))
            checks = {
                "source_array_unchanged": original.tobytes() == source_bytes,
                "coupling_and_amplitude_unchanged": unchanged <= budgets["unchanged_component_max_error"],
                "realized_half_lives": relative_error <= budgets["half_life_relative_error"],
                "z_half_fraction": mode["z_half_fraction_error"] <= budgets["mode_half_ratio_error"],
                "w_half_fraction": mode["w_half_fraction_error"] <= budgets["mode_half_ratio_error"],
                "actual_clamped_z_rhs": mode["actual_z_component_rhs_max_error"]
                    <= budgets["actual_clamped_component_rhs_error"],
                "actual_clamped_w_rhs": mode["actual_w_component_rhs_max_error"]
                    <= budgets["actual_clamped_component_rhs_error"],
                "all_edited_static_rhs": all(
                    row["edited_full_rhs_max_abs"] <= budgets["full_four_state_static_rhs_error"]
                    for row in static_checks
                ),
            }
            edits.append({
                "target": target, "edited_theta": edited.tolist(),
                "edited_parameter_indices": [1, 3],
                "realized_half_lives": list(realized),
                "half_life_max_relative_error": relative_error,
                "clamped_modes": mode, "static_rhs_checks": static_checks,
                "checks": {key: bool(value) for key, value in checks.items()},
                "pass": bool(all(checks.values())),
            })
        root_checks = {
            "all_numeric_roots_converged": all(row["converged"] for _, row in roots),
            "all_static_equation_residuals": all(
                row["static_equation_residual_max_abs"] <= budgets["static_equation_residual"]
                for _, row in roots
            ),
            "all_source_static_rhs": all(
                row["source_full_rhs_max_abs"] <= budgets["full_four_state_static_rhs_error"]
                for _, row in roots
            ),
        }
        networks.append({
            "name": case["name"], "source_theta": original.tolist(),
            "static_roots": [row for _, row in roots],
            "edits": edits, "checks": root_checks,
            "pass": bool(all(root_checks.values()) and all(row["pass"] for row in edits)),
            "prototype_inverse_evaluations": flow.inverse_evaluations,
            "prototype_max_visited_inverse_z_error": flow.max_visited_inverse_error,
        })
    rejected = []
    source = np.array(protocol["networks"][0]["source_theta"], dtype=np.float64)
    for target in protocol["illegal_targets"]:
        error = None
        try:
            editor.edit_half_lives(source, float(target["tau_z"]), float(target["tau_w"]))
        except ValueError as exc:
            error = str(exc)
        rejected.append({"kind": "target", "name": target["name"], "rejected": error is not None, "error": error})
    for case in protocol["illegal_source_parameters"]:
        error = None
        try:
            editor.edit_half_lives(np.array(case["theta"], dtype=np.float64), 1.0, 1.0)
        except ValueError as exc:
            error = str(exc)
        rejected.append({"kind": "source", "name": case["name"], "rejected": error is not None, "error": error})
    result = {
        "schema": "hepta-hcsn-half-life-direct-edit-result-v1",
        "protocol": protocol,
        "protocol_sha256": hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
        "probe_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "editor_sha256": hashlib.sha256((ROOT / "half_life_edit.py").read_bytes()).hexdigest(),
        "network_sources": network.source_manifest(),
        "uses_backpropagation": False, "uses_forward_derivatives": False,
        "uses_optimizer": False, "edited_shared_parameters": 2,
        "networks": networks, "rejected_inputs": rejected,
        "pass": bool(all(row["pass"] for row in networks) and all(row["rejected"] for row in rejected)),
        "elapsed_seconds": time.perf_counter() - started,
        "device": "CPU",
        "scope": protocol["scope"], "claim_boundary": protocol["claim_boundary"],
    }
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({
        "pass": result["pass"], "elapsed_seconds": result["elapsed_seconds"],
        "legal_edits": sum(len(row["edits"]) for row in networks),
        "rejected_invalid_inputs": sum(row["rejected"] for row in rejected),
        "max_half_life_relative_error": max(
            edit["half_life_max_relative_error"] for row in networks for edit in row["edits"]
        ),
        "max_edited_static_rhs": max(
            point["edited_full_rhs_max_abs"]
            for row in networks for edit in row["edits"] for point in edit["static_rhs_checks"]
        ),
        "output": str(args.output),
    }, indent=2))
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        attempt = 1
        while (HERE / f"half_life_edit_attempt_{attempt}_failure.json").exists():
            attempt += 1
        failure = {
            "exception": repr(exc), "traceback": traceback.format_exc(),
            "protocol_sha256": hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
            "probe_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "editor_sha256": hashlib.sha256((ROOT / "half_life_edit.py").read_bytes()).hexdigest(),
        }
        (HERE / f"half_life_edit_attempt_{attempt}_failure.json").write_text(
            json.dumps(failure, indent=2) + "\n"
        )
        raise
