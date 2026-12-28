"""Audit retained observations without generating a new ODE trajectory."""

import copy
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

import identify

HERE = Path(__file__).resolve().parent


def forbidden(*args, **kwargs):
    raise AssertionError("Independent review must not integrate new trajectories")


def nominal_from_retained(payload, protocol, model):
    times = np.asarray(payload["times"])
    measurements = [identify.observations(run["states_x_h_z"])
                    for run in payload["train"]]
    return identify.fit_edge(model, measurements, times,
                             protocol["teacher_theta"][1],
                             protocol["teacher_theta"][2], protocol["fit_times"])


def midpoint_recovery(model, measured, times, eta, amplitude):
    """Closed prefix-sum evaluation of the saved midpoint recurrence."""
    mid = (measured[:-1] + measured[1:]) / 2
    conditioned, _ = model.boundary(mid[:, [1, 3]], np.array([0., eta, amplitude]))
    risk = identify.channels_numpy(conditioned, mid[:, [0, 2]])[:, 1, 2]
    x = mid[:, 2]
    q = (x-model.low)*(model.high-x)/(-model.low*model.high)
    increments = .03*q*np.diff(times)
    cumulative = np.concatenate(([0.], np.cumsum(increments)))
    rho = np.exp(-cumulative)
    forcing = np.exp(cumulative[1:])*(-np.expm1(-increments))*1.62*risk
    H = rho*np.concatenate(([0.], np.cumsum(forcing)))
    return rho, H


def main():
    paths = ("identify.py", "protocol.json", "RESULTS.json", "raw_trajectories.json.gz")
    identities = {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in paths}
    protocol = json.loads((HERE/"protocol.json").read_text())
    saved = json.loads((HERE/"RESULTS.json").read_text())
    raw_bytes = gzip.decompress((HERE/"raw_trajectories.json.gz").read_bytes())
    assert hashlib.sha256(raw_bytes).hexdigest() == saved["raw_uncompressed_sha256"]
    raw = json.loads(raw_bytes)
    assert identities["protocol.json"] == saved["protocol_sha256"]
    for name, digest in protocol["source_sha256"].items():
        assert hashlib.sha256((HERE/name).read_bytes()).hexdigest() == digest

    identify.integrate = forbidden
    identify.solve_ivp = forbidden
    model = identify.GuardedClock()
    model.rhs = forbidden
    nominal = nominal_from_retained(raw, protocol, model)
    expected = np.asarray(nominal["coefficients_w_then_h0"])
    variants = {}
    poisoned = copy.deepcopy(raw)
    poisoned["holdout"] = {"invalid_holdout": "Must never be read during fitting"}
    variants["replace_all_holdout_data"] = nominal_from_retained(poisoned, protocol, model)
    poisoned = copy.deepcopy(raw)
    for run in poisoned["train"]:
        values = np.asarray(run["states_x_h_z"])
        values[:, [1, 4]] = np.nan
        run["states_x_h_z"] = values
    variants["replace_all_teacher_recovery_with_nan"] = nominal_from_retained(poisoned, protocol, model)
    changed_protocol = copy.deepcopy(protocol)
    changed_protocol["teacher_theta"][0] = -.4
    changed_protocol["train_initials"] = "Unavailable to the fitting contract"
    changed_protocol["holdout_initials"] = "Unavailable to the fitting contract"
    variants["replace_truth_weight_and_initial_metadata"] = nominal_from_retained(raw, changed_protocol, model)
    independence = {name: bool(np.array_equal(expected, fit["coefficients_w_then_h0"]))
                    for name, fit in variants.items()}
    changed = copy.deepcopy(raw)
    values = np.asarray(changed["train"][0]["states_x_h_z"])
    values[:, 3] += 1e-4*np.sin(np.asarray(raw["times"]))
    changed["train"][0]["states_x_h_z"] = values
    changed_fit = nominal_from_retained(changed, protocol, model)
    observation_effect = float(np.max(abs(expected-changed_fit["coefficients_w_then_h0"])))
    independence["changing_observed_training_data_changes_fit"] = observation_effect > 1e-9

    times = np.asarray(raw["times"])
    clean = [identify.observations(run["states_x_h_z"]) for run in raw["train"]]
    eta, amplitude = protocol["teacher_theta"][1:]
    replicated, quadrature = [], []
    for dt in protocol["measurement_steps"]:
        stride = round(dt/(times[1]-times[0]))
        ts = times[::stride]
        for noise in protocol["observation_noise_std"]:
            rng = np.random.default_rng(protocol["noise_seed"])
            observed = [(data+rng.normal(0, noise, data.shape))[::stride] for data in clean]
            fit = identify.fit_edge(model, observed, ts, eta, amplitude, protocol["fit_times"])
            original = next(row for row in saved["fits"]
                            if row["measurement_step"] == dt and row["observation_noise_std"] == noise)
            error = float(np.max(abs(np.asarray(fit["coefficients_w_then_h0"])
                                     -original["coefficients_w_then_h0"])))
            replicated.append({"measurement_step": dt, "noise_std": noise,
                               "coefficient_max_difference": error, "rank": fit["rank"],
                               "design_shape": fit["design_shape"], "passed": error < 1e-12})
        defects, recovery_errors = [], []
        for source, data in zip(raw["train"], clean):
            observed = data[::stride]
            X, y = identify.design(model, observed, ts, eta, amplitude)
            h_truth = np.asarray(source["states_x_h_z"])[::stride, 4]
            truth = np.array([protocol["teacher_theta"][0], h_truth[0]])
            defects.extend((X@truth-y).tolist())
            rho, H = midpoint_recovery(model, observed, ts, eta, amplitude)
            recovery_errors.extend((rho*h_truth[0]+H-h_truth).tolist())
        quadrature.append({"measurement_step": dt,
                           "true_coefficient_integral_defect_rmse": float(np.sqrt(np.mean(np.square(defects)))),
                           "midpoint_recovery_rmse": float(np.sqrt(np.mean(np.square(recovery_errors)))),
                           "scope": "Teacher h and w used only after fitting to audit quadrature, never as fit inputs."})

    holdout = []
    for run in raw["holdout"]:
        reference = np.asarray(run["reference"]["states_x_h_z"])
        error = np.asarray(run["fitted"]["states_x_h_z"])-reference
        zero = np.asarray(run["zero_edge"]["states_x_h_z"])-reference
        holdout.append({"observed_x_z_rmse": float(np.sqrt(np.mean(error[:, [0, 2, 3, 5]]**2))),
                        "target_cell_x_z_rmse": float(np.sqrt(np.mean(error[:, [3, 5]]**2))),
                        "target_cell_zero_edge_rmse": float(np.sqrt(np.mean(zero[:, [3, 5]]**2)))})
    local, _ = identify.design(model, clean[0], times, eta, amplitude)
    duplicate = np.column_stack((local[:, 0], local[:, 0], local[:, 1]))
    null = np.array([1., -1., 0.])
    unchanged = all(hashlib.sha256((HERE/name).read_bytes()).hexdigest() == digest
                    for name, digest in identities.items())
    result = {"schema": "hcsn-integral-identification-independent-review-v1",
              "input_sha256": identities,
              "review_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "new_ode_integrations": 0, "frozen_inputs_unchanged": unchanged,
              "nominal_coefficients_w_then_h0": expected.tolist(),
              "data_independence_checks": independence,
              "changed_observation_coefficient_max_effect": observation_effect,
              "all_nine_saved_fits_replicated": replicated,
              "quadrature_diagnostics": quadrature, "holdout_metric_recalculation": holdout,
              "duplicate_input_rank": int(np.linalg.matrix_rank(duplicate)),
              "duplicate_input_null_residual": float(abs(duplicate@null).max()),
              "passed": bool(unchanged and all(independence.values()) and all(r["passed"] for r in replicated)
                             and np.linalg.matrix_rank(duplicate) == 2 and np.max(abs(duplicate@null)) == 0),
              "scope": "Known fixed model family and stored observations; no statistical robustness, new trajectory, feedback loop, representation learning or speed claim."}
    target = HERE/"independent_review_evidence.json"
    with target.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result, indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
