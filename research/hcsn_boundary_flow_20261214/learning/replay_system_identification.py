"""Independent NumPy replay of a completed synthetic BP identification run.

Uses the separately implemented analytic field, with forward sensitivities for
the fixed physical initial state and all boundary observation terms. Does not
rerun Adam or interpret replay time as a training algorithm comparison.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from independent_review import IndependentField

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_state(state):
    assert np.isfinite(state).all()
    assert np.all((-1 <= state[0::3]) & (state[0::3] <= .3))
    assert np.all((0 <= state[1::3]) & (state[1::3] <= 1.62))
    assert np.all((-2 <= state[2::3]) & (state[2::3] <= .6))


def sample_observations(field, initial, drives, theta, protocol, physical_initial_column=False):
    state = initial.copy()
    sensitivity = np.zeros((len(state), 4))
    for cell in range(len(state) // 3):
        index = 3 * cell
        channel = field.channels(0., state[index + 2], theta[2])
        state[index] -= channel["b"]
        sensitivity[index, 2] = -channel["be"]
    if physical_initial_column:
        sensitivity[0, 3] = 1.
    check_state(state)
    observed, derivatives = [], []
    def rhs(y, s, drive):
        check_state(y)
        value, jy, jp = field.evaluate(y, theta, drive)
        tangent = jy @ s
        tangent[:, :3] += jp
        assert np.isfinite(value).all() and np.isfinite(tangent).all()
        return value, tangent
    dt = protocol["dt"]
    for step, drive in enumerate(drives):
        f, tangent = rhs(state, sensitivity, drive)
        first, dfirst = state + dt * f, sensitivity + dt * tangent
        f, tangent = rhs(first, dfirst, drive)
        second = .75 * state + .25 * (first + dt * f)
        dsecond = .75 * sensitivity + .25 * (dfirst + dt * tangent)
        f, tangent = rhs(second, dsecond, drive)
        state = state / 3 + (2 / 3) * (second + dt * f)
        sensitivity = sensitivity / 3 + (2 / 3) * (dsecond + dt * tangent)
        check_state(state)
        if step + 1 in protocol["observed_steps"]:
            physical, derivative = state.copy(), sensitivity.copy()
            for cell in range(len(state) // 3):
                index = 3 * cell
                channel = field.channels(state[index], state[index + 2], theta[2])
                physical[index] += channel["b"]
                derivative[index] += channel["bz"] * sensitivity[index + 2]
                derivative[index, 2] += channel["be"]
            observed.append(physical)
            derivatives.append(derivative)
    return np.stack(observed), np.stack(derivatives)


def panel_observations(field, panel, theta, protocol):
    initial = np.asarray(panel["physical_initial_state"])
    drives = np.asarray(panel["drive_by_step"])
    values, derivatives = [], []
    for sample in range(len(initial)):
        value, derivative = sample_observations(field, initial[sample], drives[:, sample],
                                               theta, protocol, sample == 0)
        values.append(value)
        derivatives.append(derivative)
    return np.stack(values, 1), np.stack(derivatives, 1)


def metrics(observed, target, protocol):
    residual = observed - target
    scale = np.asarray(protocol["channel_scales"] * (observed.shape[-1] // 3))
    loss = float(np.mean((residual / scale)**2))
    return {"normalized_mse": loss, "normalized_rmse": float(np.sqrt(loss)),
            "physical_channel_rmse": [float(np.sqrt(np.mean(residual[..., c::3]**2))) for c in range(3)],
            "physical_channel_max_abs": [float(np.max(np.abs(residual[..., c::3]))) for c in range(3)]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    started = time.perf_counter()
    protocol_path = HERE / "system_identification_protocol_v1.json"
    protocol = json.loads(protocol_path.read_text())
    result = json.loads(args.result.read_text())
    assert result["source_sha256"]["protocol"] == sha(protocol_path)
    assert result["source_sha256"]["training_script"] == sha(HERE / "train_system_identification.py")
    assert result["source_sha256"]["flow"] == sha(HERE / "torch_crosscheck.py")
    table = HERE.parent / "reference/liquidity_field_table_v1.json"
    assert result["source_sha256"]["table"] == sha(table)
    assert result["optimizer_updates"] == protocol["optimizer"]["updates"]
    field = IndependentField(table, protocol["graph"], 4.)
    replay, comparisons = {}, []
    gradient = None
    for name, panel in protocol["panels"].items():
        target, _ = panel_observations(field, panel, np.asarray(protocol["teacher_theta"]), protocol)
        replay[name] = {}
        for stage, theta_name in (("baseline", "student_initial_theta"), ("final", "student_final_theta")):
            theta = np.asarray(result[theta_name])
            predicted, derivatives = panel_observations(field, panel, theta, protocol)
            measured = metrics(predicted, target, protocol)
            replay[name][stage] = measured
            for key, value in measured.items():
                delta = float(np.max(np.abs(np.asarray(value) - result[stage][name][key])))
                assert delta < 1e-10
                comparisons.append({"panel": name, "stage": stage, "metric": key, "absolute_difference": delta})
            if name == "train" and stage == "baseline":
                scale = np.asarray(protocol["channel_scales"] * field.graph.shape[0])
                physical_gradient = np.sum((2 * (predicted - target) / scale**2)[..., None] * derivatives,
                                           axis=(0, 1, 2)) / predicted.size
                w, eta, amplitude = theta
                sigma_eta, sigma_amp = (eta - .3) / .9, amplitude / .00049
                transform = np.array([.5 * (1 - (w / .5)**2),
                                      .9 * sigma_eta * (1 - sigma_eta),
                                      .00049 * sigma_amp * (1 - sigma_amp), 1.])
                gradient = physical_gradient * transform
    gradient_rows = []
    for independent, row in zip(gradient, result["gradient_check"]["records"], strict=True):
        error = abs(float(independent) - row["autograd"])
        assert error < 1e-9
        assert row["absolute_difference"] == abs(row["autograd"] - row["central_difference"])
        assert row["absolute_difference"] <= row["budget"]
        gradient_rows.append({"coordinate": row["coordinate"], "analytic_forward_gradient": float(independent),
                              "torch_gradient": row["autograd"], "absolute_difference": error,
                              "torch_finite_difference_budget_fraction": row["absolute_difference"] / row["budget"]})
    expected_rollouts = 2 + 2 + 9 + protocol["optimizer"]["updates"] + 2
    assert result["strict_rhs_calls"] == expected_rollouts * protocol["steps"] * 3
    assert result["strict_state_domain_checks"] == expected_rollouts * (protocol["steps"] * 4 + 1)
    checks = {}
    for name, gate in (("train", "training"), ("heldout", "heldout")):
        initial, final = replay[name]["baseline"], replay[name]["final"]
        checks[name + "_relative_quality"] = bool(final["normalized_mse"] / initial["normalized_mse"] <= protocol["quality_gates"][gate + "_mse_ratio_max"])
        checks[name + "_absolute_quality"] = bool(final["normalized_rmse"] <= protocol["quality_gates"][gate + "_normalized_rmse_max"])
        assert checks[name + "_relative_quality"] == result["checks"][name + "_relative_quality"]
        assert checks[name + "_absolute_quality"] == result["checks"][name + "_absolute_quality"]
    report = {"schema": "hcsn-independent-system-identification-replay-v1", "replay_agrees": True,
              "source_sha256": {"result": sha(args.result), "protocol": sha(protocol_path),
                                 "analytic_field": sha(HERE / "independent_review.py"), "review_script": sha(__file__)},
              "replayed_metrics": replay, "metric_comparisons": comparisons,
              "gradient_comparisons": gradient_rows, "quality_checks": checks,
              "expected_rhs_calls": expected_rollouts * protocol["steps"] * 3,
              "expected_strict_state_checks": expected_rollouts * (protocol["steps"] * 4 + 1),
              "replay_only_wall_seconds": time.perf_counter() - started,
              "training_reexecuted": False,
              "scope": "Independent numeric replay of fixed teacher/baseline/final model trajectories and initial objective gradients. Does not establish uniqueness, natural-data generalization or comparative training speed."}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
