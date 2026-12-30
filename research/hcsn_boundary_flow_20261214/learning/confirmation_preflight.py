"""Validate the shared reverse adjoint against archived independent Torch BP.

This historical input replay does not run either confirmation optimizer. All
reference Torch values are from the frozen official CPU result, not recomputed
using the new common implementation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from shared_identification_core import SharedFlow, PARAMETER_SCALE


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify(table, protocol_path, archived_result_path, tolerance=1e-10):
    started = time.perf_counter()
    protocol = json.loads(Path(protocol_path).read_text())
    archived = json.loads(Path(archived_result_path).read_text())
    assert archived["source_sha256"]["protocol"] == sha(protocol_path)
    assert archived["source_sha256"]["table"] == sha(table)
    panel = protocol["panels"]["train"]
    model = SharedFlow(table, protocol)
    target = model.evaluate(np.asarray(protocol["teacher_theta"]), panel)["observed"]
    theta = np.asarray(protocol["student_initial_theta"])
    value = model.evaluate(theta, panel, target, "both")
    forward, adjoint = value["forward_gradient"], value["adjoint_gradient"]
    w, eta, amplitude = theta
    sigmoid_eta, sigmoid_amp = (eta - .3) / .9, amplitude / .00049
    physical_to_old_raw = np.array([.5 * (1 - (w / .5)**2),
                                   .9 * sigmoid_eta * (1 - sigmoid_eta),
                                   .00049 * sigmoid_amp * (1 - sigmoid_amp)])
    raw_gradient = adjoint / PARAMETER_SCALE * physical_to_old_raw
    replay_gradients = [*raw_gradient, value["initial_physical_gradient"][0, 0]]
    comparisons = []
    for replay, row in zip(replay_gradients, archived["gradient_check"]["records"], strict=True):
        difference = abs(float(replay) - row["autograd"])
        comparisons.append({"coordinate": row["coordinate"], "shared_adjoint": float(replay),
                            "archived_torch_autograd": row["autograd"],
                            "absolute_difference": difference, "pass": difference <= tolerance})
    # The archived objective records only a00. A separate physical z00 finite
    # difference checks the otherwise easy-to-omit initial inverse -b_z chain.
    difference_step, perturbed_losses = 1e-5, []
    for sign in (-1., 1.):
        initial = np.array(panel["physical_initial_state"])
        initial[0, 2] += sign * difference_step
        perturbed_panel = {**panel, "physical_initial_state": initial}
        perturbed_losses.append(model.evaluate(theta, perturbed_panel, target)["mse"])
    finite_z = (perturbed_losses[1] - perturbed_losses[0]) / (2 * difference_step)
    analytic_z = float(value["initial_physical_gradient"][0, 2])
    z_error = abs(finite_z - analytic_z)
    forward_reverse_error = float(np.max(np.abs(forward - adjoint)))
    baseline_error = abs(value["mse"] - archived["baseline"]["train"]["normalized_mse"])
    checks = {"archived_torch_gradient": all(row["pass"] for row in comparisons),
              "forward_reverse_gradient": forward_reverse_error <= tolerance,
              "archived_baseline_loss": baseline_error <= tolerance,
              "initial_physical_z_inverse_chain": z_error <= tolerance}
    return {"schema": "hcsn-shared-adjoint-preflight-v1", "pass": all(checks.values()),
            "checks": checks, "absolute_tolerance": tolerance,
            "source_sha256": {"shared_flow": sha(Path(__file__).parent / "shared_identification_core.py"),
                              "preflight": sha(__file__), "table": sha(table),
                              "historical_protocol": sha(protocol_path), "archived_torch_result": sha(archived_result_path)},
            "forward_normalized_gradient": forward.tolist(), "adjoint_normalized_gradient": adjoint.tolist(),
            "forward_reverse_max_abs_difference": forward_reverse_error,
            "archived_baseline_abs_difference": baseline_error,
            "archived_torch_comparisons": comparisons,
            "initial_physical_z_check": {"analytic": analytic_z, "central_difference": finite_z,
                                          "difference_step": difference_step, "absolute_difference": z_error},
            "rhs_calls_including_checks": model.rhs_calls, "strict_state_checks": model.state_checks,
            "panel_evaluations": model.panel_evaluations, "seconds": time.perf_counter() - started,
            "confirmation_training_executed": False,
            "scope": "Independent archived Torch gradient plus forward/reverse and initial-inverse numerical checks; no confirmation optimization or general derivative proof."}


def main():
    parser = argparse.ArgumentParser()
    for name in ("table", "historical-protocol", "archived-result", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    result = verify(args.table, args.historical_protocol, args.archived_result)
    with args.output.open("x") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False))
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
