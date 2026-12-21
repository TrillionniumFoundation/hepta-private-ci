"""Paired BP/TRF development on immutable previously observed prefix data."""

import argparse
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

IMPORT_STARTED = time.perf_counter()
import numpy as np
import scipy


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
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
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_v1/test_latent_fit.py",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_v1/block_jacobian.py",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1/fit_gn.py",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1/test_fit_gn.py",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1/test_saved_driver.py",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1/run_saved_development.py",
    "research/hcsn_boundary_only_20261219/qvi_unknown_state_gn_v1/DEVELOPMENT_PROTOCOL.json"
]


def admit_sources(commit, published_ref, output):
    if len(commit) != 40 or any(character not in "0123456789abcdef" for character in commit):
        raise ValueError("Full source commit identity required")
    if not published_ref.startswith("refs/remotes/"):
        raise ValueError("Remote-tracking publication ref required")
    subprocess.run(["git", "check-ref-format", published_ref], cwd=ROOT, check=True, capture_output=True)
    tip = subprocess.check_output(["git", "rev-parse", "--verify", published_ref], cwd=ROOT).decode().strip()
    subprocess.run(["git", "merge-base", "--is-ancestor", commit, tip], cwd=ROOT, check=True, capture_output=True)
    sources, manifest = {}, []
    for relative in SOURCE_PATHS:
        payload = (ROOT / relative).read_bytes()
        if payload != subprocess.check_output(["git", "show", commit + ":" + relative], cwd=ROOT):
            raise ValueError("Source differs from published commit: " + relative)
        sources[relative] = payload
        manifest.append({"path": relative, "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()})
    if any(name in sys.modules for name in ("run_training", "run_forecast", "latent_fit", "qvi_dynamic", "test_qvi_dynamic", "fit_gn")):
        raise ValueError("Use a fresh process without preloaded research modules")
    output.mkdir(parents=True, exist_ok=False)
    snapshot = output / "source_snapshot"
    for relative, payload in sources.items():
        destination = snapshot / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(payload)
    prefix = snapshot / "research/hcsn_boundary_only_20261219"
    sys.path[:0] = [str(prefix / name) for name in ("qvi_dynamic_v1", "qvi_unknown_state_v1", "qvi_unknown_state_gn_v1")]
    training, legacy, runner, gauss_newton = [importlib.import_module(name) for name in
                                            ("run_training", "latent_fit", "run_forecast", "fit_gn")]
    layer, core = training.model.modules()
    reference = layer.reference()
    modules = (training, legacy, runner, gauss_newton, gauss_newton.latent, gauss_newton.block,
               training.model, sys.modules["test_qvi_dynamic"], layer, core, reference, reference.positive_reference)
    admitted = {(snapshot / relative).resolve() for relative in sources}
    if any(Path(module.__file__).resolve() not in admitted for module in modules):
        raise ValueError("Unmanifested scientific module executed")
    if any((snapshot / relative).read_bytes() != payload for relative, payload in sources.items()):
        raise ValueError("Frozen source changed during import")
    protocol = json.loads(sources[HERE.relative_to(ROOT).as_posix() + "/DEVELOPMENT_PROTOCOL.json"])
    return training, legacy, runner, gauss_newton, protocol, manifest, tip


def run(arguments):
    started = IMPORT_STARTED
    output = arguments.output.resolve()
    if output == HERE or not output.is_relative_to(HERE):
        raise ValueError("Output must be a new descendant of the GN experiment directory")
    training, legacy, runner, gauss_newton, protocol, manifest, tip = admit_sources(
        arguments.source_commit, arguments.published_ref, output)
    payload = arguments.observations.read_bytes()
    if hashlib.sha256(payload).hexdigest() != protocol["observations_sha256"] or len(payload) != protocol["observations_bytes"]:
        raise ValueError("Saved development observations differ from their frozen identity")
    if arguments.level not in protocol["levels"]:
        raise ValueError("Undeclared development noise level")
    with (output / "observations.npz").open("xb") as stream:
        stream.write(payload)
    with np.load(io.BytesIO(payload), allow_pickle=False) as stored:
        arrays = {name: stored[name].copy() for name in stored.files}
    raw = {split: [{name: arrays[split + "_" + name][index] for name in ("u", "target", "x0", "b0")}
                  for index in range(protocol["train_trajectories" if split == "train" else "new_trajectories"])]
           for split in ("train", "new")}
    noise = protocol["noise_standard_deviations"][arguments.level]
    setup_clock = time.perf_counter()
    setup_counts = {"scalar_qvi_calls": 0, "scalar_qvi_solves": 0, "scalar_root_iterations": 0,
                    "incomplete_work_calls": 0}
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
        runner.save_json(output / "setup_failure.json", {"counts": setup_counts,
            "seconds": time.perf_counter() - setup_clock, "error": type(error).__name__ + ": " + str(error)})
        raise
    finally:
        reference.boundary = original_boundary
    setup_seconds = time.perf_counter() - setup_clock
    runner.save_json(output / "receipt.json", {"source_commit": arguments.source_commit, "published_tip": tip,
        "source_manifest": manifest, "protocol": protocol, "level": arguments.level,
        "numpy": np.__version__, "scipy": scipy.__version__, "python": sys.version,
        "platform": platform.platform(), "execution_provider": arguments.provider,
        "provider_attribution": "Operator-declared; this runner does not attest infrastructure allocation.",
        "cpu_count": os.cpu_count(), "thread_environment": {name: os.environ.get(name) for name in
            ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
        "experimental_rng_calls": 0, "new_qualification": False,
        "template_setup_seconds": setup_seconds, "template_setup_counts": setup_counts})
    common = time.perf_counter() - started
    offset = (protocol["seed"] + arguments.level) % len(protocol["arms"])
    order = protocol["arms"][offset:] + protocol["arms"][:offset]
    result = {"seed": protocol["seed"], "level": arguments.level, "noise_std": noise,
              "arm_order": order, "common_seconds_per_arm": common,
              "common_setup_counts": setup_counts, "template_setup_seconds": setup_seconds, "methods": {}}
    for name in order:
        clock = time.perf_counter()
        report = result["methods"][name] = {"status": "rejected", "endpoint_pass": False}
        fitting = legacy if name == "latent_bp" else gauss_newton
        try:
            settings = {key: protocol[key] for key in fitting.FIT_FIELDS if key != "optimizer"}
            settings["optimizer"] = protocol["optimizers"][name]
            data = runner.observed_rows(raw["train"], arrays["train_normalized_noise"], noise, protocol["train_prefix_steps"], "latent")
            fitted = fitting.fit(training, template, data, "latent", settings)
            report.update(status=fitted["status"], fit_counts=fitted["counts"], fit_seconds=fitted["wall_seconds"])
            runner.save_json(output / (name + "_before_forecast.json"), fitted)
            if fitted["status"] != "candidate":
                raise ValueError("Training fit rejected; no fallback")
            weights = np.asarray(fitted["vector"][:5])
            report["parameters"] = weights
            calibrations, report["calibrations"] = [], []
            calibration_rows = runner.observed_rows(raw["new"], arrays["new_normalized_noise"], noise, protocol["calibration_steps"], "latent")
            for index, row in enumerate(calibration_rows):
                calibrated = fitting.fit(training, template, [row], "latent", settings, fixed_parameters=weights.copy())
                report["calibrations"].append({"trajectory": index, "status": calibrated["status"],
                    "counts": calibrated["counts"], "wall_seconds": calibrated["wall_seconds"]})
                calibrations.append(calibrated)
                runner.save_json(output / (name + f"_calibration{index}_before_forecast.json"), calibrated)
                if calibrated["status"] != "candidate":
                    raise ValueError("Independent calibration rejected; no fallback")
            report["calibration_seconds"] = sum(entry["wall_seconds"] for entry in calibrations)
            for split, vector, prefix, fixed in (
                    ("train", fitted["vector"], protocol["train_prefix_steps"], None),
                    ("new", np.concatenate([entry["vector"] for entry in calibrations]), protocol["calibration_steps"], weights)):
                report[split + "_future"] = {"counts": legacy.counters(training)}
                runner.forecast(training, legacy, template, vector, raw[split], "latent", prefix, fixed,
                    output / (name + "_" + split + "_forecast.npz"), report[split + "_future"])
            ceiling = max(protocol["forecast_rmse_floor"], protocol["forecast_rmse_noise_multiplier"] * noise)
            report.update(rmse_ceiling=ceiling, parameter_max_error=float(np.max(np.abs(weights - protocol["teacher_parameters"]))),
                endpoint_pass=all(report[split]["forecast_rmse"] <= ceiling and report[split]["mass_error"] <= protocol["mass_tolerance"]
                                  for split in ("train_future", "new_future")))
        except Exception as error:
            report.update(status="rejected", endpoint_pass=False, error=type(error).__name__ + ": " + str(error),
                          partial_trace=getattr(error, "partial_trace", None))
        report.update(exclusive_seconds=time.perf_counter() - clock)
        report["inclusive_seconds"] = common + report["exclusive_seconds"]
        report["inclusive_scope"] = "Common startup and template plus arm computation and detailed evidence; excludes arm summary serialization."
        persistence_clock = time.perf_counter()
        runner.save_json(output / (name + "_report.json"), report)
        report["arm_report_persistence_seconds"] = time.perf_counter() - persistence_clock
        report["standalone_through_arm_report_seconds"] = common + time.perf_counter() - clock
        report["standalone_scope"] = "Through arm summary write; excludes subsequent stdout, final process result and external admission/collection."
        print(json.dumps(runner.serial({"method": name, "status": report["status"], "endpoint_pass": report["endpoint_pass"],
                                       "inclusive_seconds": report["inclusive_seconds"]})), flush=True)
    result["process_wall_seconds_before_final_save"] = time.perf_counter() - started
    runner.save_json(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--published-ref", required=True)
    parser.add_argument("--observations", type=Path, required=True)
    parser.add_argument("--level", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--provider", required=True)
    arguments = parser.parse_args()
    sys.dont_write_bytecode = True
    run(arguments)


if __name__ == "__main__":
    main()
