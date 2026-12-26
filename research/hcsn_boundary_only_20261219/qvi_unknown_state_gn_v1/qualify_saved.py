"""Frozen GN holdout adapter consuming original admitted observation bytes."""

import hashlib
import io
import re
import time

import numpy as np


SOURCE_PATHS = [
    "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/PROTOCOL.json",
    "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/qvi_dynamic.py",
    "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/test_qvi_dynamic.py",
    "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/run_training.py",
    "research/hcsn_boundary_only_20261219/qvi_boundary_layer.py",
    "research/hcsn_audit_20261219/causal_population_completion_v1/population_flow.py",
    "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py",
    "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/stationary_reset_qvi.py",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_v1/PROTOCOL.json",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_v1/latent_fit.py",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_v1/run_forecast.py",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_v1/block_jacobian.py",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1/fit_gn.py",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1/qualify_saved.py",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1/HOLDOUT_PROTOCOL.json",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1/HOLDOUT_INTENT.json"
]


def load_observations(payload, expected_sha256, protocol):
    if not isinstance(payload, bytes) or not isinstance(expected_sha256, str) or re.fullmatch("[0-9a-f]{64}", expected_sha256) is None:
        raise ValueError("Explicit immutable observation bytes and SHA256 are required")
    if hashlib.sha256(payload).hexdigest() != expected_sha256:
        raise ValueError("Observation bytes differ from the published case manifest")
    with np.load(io.BytesIO(payload), allow_pickle=False) as archive:
        arrays = {name: archive[name].copy() for name in archive.files}
    expected = {}
    for split, count, prefix, suffix in (
            ("train", protocol["train_trajectories"], protocol["train_prefix_steps"], protocol["train_forecast_steps"]),
            ("new", protocol["new_trajectories"], protocol["calibration_steps"], protocol["new_forecast_steps"])):
        steps = prefix + suffix
        for name, shape in {"u": (count, steps, 3), "target": (count, steps, 2),
                            "x0": (count, 21), "b0": (count, 3), "teacher_x": (count, steps + 1, 21),
                            "teacher_b": (count, steps + 1, 3), "teacher_e": (count, steps, 3),
                            "normalized_noise": (count, prefix, 2)}.items():
            expected[split + "_" + name] = shape
    if set(arrays) != set(expected):
        raise ValueError("Observation array inventory differs from the frozen model")
    for name, values in arrays.items():
        if values.shape != expected[name] or values.dtype != np.dtype("float64") or not np.isfinite(values).all():
            raise ValueError("Invalid frozen observation array: " + name)
    return arrays


def run_case(training, fitting, legacy, protocol, seed, level, observations_bytes,
             observations_sha256, directory, startup_seconds):
    """Execute one case after the caller's immutable source/provider admission."""
    started = time.perf_counter()
    if protocol["schema"] != "hcsn.unknown-state.saved-gn-holdout.v1" or protocol["arms"] != ["latent_gn"]:
        raise ValueError("Frozen GN holdout protocol required")
    if type(seed) is not int or seed not in protocol["qualification_seeds"] or type(level) is not int or not 0 <= level < len(protocol["noise_standard_deviations"]):
        raise ValueError("Case is not in the declared holdout Cartesian product")
    if not np.isfinite(startup_seconds) or startup_seconds < 0:
        raise ValueError("Measured nonnegative worker startup time required")
    arrays = load_observations(observations_bytes, observations_sha256, protocol)
    with (directory / "observations.npz").open("xb") as stream:
        stream.write(observations_bytes)
    raw = {split: [{name: arrays[split + "_" + name][index] for name in ("u", "target", "x0", "b0")}
                  for index in range(protocol["train_trajectories" if split == "train" else "new_trajectories"])]
           for split in ("train", "new")}
    setup_counts = {"scalar_qvi_calls": 0, "scalar_qvi_solves": 0, "scalar_root_iterations": 0, "incomplete_work_calls": 0}
    setup_clock = time.perf_counter()
    layer, _ = training.model.modules()
    reference = layer.reference()
    original_boundary = reference.boundary

    def counted_boundary(*positional, **keywords):
        setup_counts["scalar_qvi_calls"] += 1
        try:
            answer = original_boundary(*positional, **keywords)
        except Exception:
            setup_counts["incomplete_work_calls"] += 1
            raise
        setup_counts["scalar_qvi_solves"] += 1
        setup_counts["scalar_root_iterations"] += answer["iterations"]
        return answer

    reference.boundary = counted_boundary
    try:
        template = training.configuration()
    except Exception as error:
        legacy.save_json(directory / "setup_failure.json", {"counts": setup_counts,
            "seconds": time.perf_counter() - setup_clock, "error": type(error).__name__ + ": " + str(error)})
        raise
    finally:
        reference.boundary = original_boundary
    setup_seconds = time.perf_counter() - setup_clock
    legacy.save_json(directory / "input_receipt.json", {"seed": seed, "level": level,
        "observations_sha256": observations_sha256, "observations_bytes": len(observations_bytes),
        "upstream_science_commit": protocol["upstream_science_commit"], "intent_commit": protocol["intent_commit"],
        "experimental_rng_calls": 0, "template_setup_seconds": setup_seconds, "template_setup_counts": setup_counts})
    common = startup_seconds + time.perf_counter() - started
    noise = protocol["noise_standard_deviations"][level]
    report = {"status": "rejected", "endpoint_pass": False}
    result = {"seed": seed, "level": level, "noise_std": noise, "arm_order": ["latent_gn"],
              "common_seconds_per_arm": common, "common_setup_counts": setup_counts,
              "template_setup_seconds": setup_seconds, "methods": {"latent_gn": report}}
    clock = time.perf_counter()
    try:
        settings = {key: protocol[key] for key in fitting.FIT_FIELDS}
        observed = legacy.observed_rows(raw["train"], arrays["train_normalized_noise"], noise, protocol["train_prefix_steps"], "latent")
        fitted = fitting.fit(training, template, observed, "latent", settings)
        report.update(status=fitted["status"], fit_counts=fitted["counts"], fit_seconds=fitted["wall_seconds"])
        legacy.save_json(directory / "latent_gn_before_forecast.json", fitted)
        if fitted["status"] != "candidate":
            raise ValueError("Training fit rejected; no fallback")
        weights = np.asarray(fitted["vector"][:5]).copy()
        report["parameters"] = weights
        calibrations, report["calibrations"] = [], []
        rows = legacy.observed_rows(raw["new"], arrays["new_normalized_noise"], noise, protocol["calibration_steps"], "latent")
        for index, row in enumerate(rows):
            calibrated = fitting.fit(training, template, [row], "latent", settings, fixed_parameters=weights.copy())
            calibrations.append(calibrated)
            report["calibrations"].append({"trajectory": index, "status": calibrated["status"],
                "counts": calibrated["counts"], "wall_seconds": calibrated["wall_seconds"]})
            legacy.save_json(directory / f"latent_gn_calibration{index}_before_forecast.json", calibrated)
            if calibrated["status"] != "candidate":
                raise ValueError("Independent calibration rejected; no fallback")
        report["calibration_seconds"] = sum(entry["wall_seconds"] for entry in calibrations)
        for split, vector, prefix, fixed in (
                ("train", fitted["vector"], protocol["train_prefix_steps"], None),
                ("new", np.concatenate([entry["vector"] for entry in calibrations]), protocol["calibration_steps"], weights)):
            report[split + "_future"] = {"counts": fitting.latent.counters(training)}
            legacy.forecast(training, fitting.latent, template, vector, raw[split], "latent", prefix, fixed,
                            directory / ("latent_gn_" + split + "_forecast.npz"), report[split + "_future"])
        ceiling = max(protocol["forecast_rmse_floor"], protocol["forecast_rmse_noise_multiplier"] * noise)
        report.update(rmse_ceiling=ceiling, parameter_max_error=float(np.max(np.abs(weights - protocol["teacher_parameters"]))),
            endpoint_pass=all(report[split]["forecast_rmse"] <= ceiling and report[split]["mass_error"] <= protocol["mass_tolerance"]
                              for split in ("train_future", "new_future")))
    except Exception as error:
        report.update(status="rejected", endpoint_pass=False, error=type(error).__name__ + ": " + str(error),
                      partial_trace=getattr(error, "partial_trace", None))
    report["exclusive_seconds"] = time.perf_counter() - clock
    report["inclusive_seconds"] = common + report["exclusive_seconds"]
    report["inclusive_scope"] = "Startup, template and arm through detailed evidence; arm summary serialization excluded."
    persistence_clock = time.perf_counter()
    legacy.save_json(directory / "latent_gn_report.json", report)
    report["arm_report_persistence_seconds"] = time.perf_counter() - persistence_clock
    report["standalone_through_arm_report_seconds"] = startup_seconds + time.perf_counter() - started
    report["standalone_scope"] = "Through arm summary write; final result and external collection/admission excluded."
    result["process_wall_seconds_before_final_save"] = startup_seconds + time.perf_counter() - started
    legacy.save_json(directory / "result.json", result)
    return result
