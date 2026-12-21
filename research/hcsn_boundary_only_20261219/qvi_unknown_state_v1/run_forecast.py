"""Frozen unknown-state prefix fitting and genuinely future-only evaluation."""

import sys
sys.dont_write_bytecode = True
import time
IMPORT_STARTED = time.perf_counter()
import argparse
import ast
import copy
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

import numpy as np
import scipy


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE_SNAPSHOT = None


def serial(value):
    if isinstance(value, (np.ndarray, np.generic)):
        return serial(value.tolist())
    if isinstance(value, dict):
        return {name: serial(item) for name, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(item) for item in value]
    if isinstance(value, float) and not np.isfinite(value):
        return {"nonfinite": repr(value)}
    return value


def save_json(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(serial(value), indent=2, allow_nan=False) + "\n")


def save_arrays(path, values):
    with path.open("xb") as stream:
        np.savez_compressed(stream, **values)


def load_sources(commit, published_ref):
    global SOURCE_SNAPSHOT
    if len(commit) != 40 or any(character not in "0123456789abcdef" for character in commit):
        raise ValueError("Exact source commit required")
    if not published_ref.startswith("refs/remotes/"):
        raise ValueError("A local remote-tracking publication ref is required")
    subprocess.run(["git", "check-ref-format", published_ref], cwd=ROOT, check=True, capture_output=True)
    tip = subprocess.check_output(["git", "rev-parse", "--verify", published_ref], cwd=ROOT).decode().strip()
    subprocess.run(["git", "merge-base", "--is-ancestor", commit, tip], cwd=ROOT, check=True, capture_output=True)
    training_path = HERE.parent / "qvi_dynamic_v1/run_training.py"
    tree = ast.parse(training_path.read_text())
    declared = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == "SOURCE_PATHS" for target in node.targets))
    paths = {ROOT / relative for relative in declared}
    paths.update(HERE / name for name in ("run_forecast.py", "latent_fit.py", "test_latent_fit.py", "PROTOCOL.json"))
    manifest, snapshots = [], {}
    for path in sorted(paths):
        relative = path.relative_to(ROOT).as_posix()
        actual = path.read_bytes()
        if actual != subprocess.check_output(["git", "show", f"{commit}:{relative}"], cwd=ROOT):
            raise ValueError("Source differs from published commit: " + relative)
        manifest.append({"path": relative, "bytes": len(actual), "sha256": hashlib.sha256(actual).hexdigest()})
        snapshots[relative] = actual
    names = ("run_training", "latent_fit", "qvi_dynamic", "test_qvi_dynamic")
    if any(name in sys.modules for name in names):
        raise ValueError("Preloaded research modules are not admitted; use a fresh process")
    SOURCE_SNAPSHOT = tempfile.TemporaryDirectory(prefix="hcsn-verified-source-")
    snapshot_root = Path(SOURCE_SNAPSHOT.name)
    for relative, payload in snapshots.items():
        destination = snapshot_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(payload)
    source_directory = snapshot_root / HERE.relative_to(ROOT)
    training_directory = snapshot_root / training_path.parent.relative_to(ROOT)
    sys.path[:0] = [str(source_directory), str(training_directory)]
    training, fitting = importlib.import_module("run_training"), importlib.import_module("latent_fit")
    layer, core = training.model.modules()
    reference = layer.reference()
    modules = (training, fitting, training.model, sys.modules["test_qvi_dynamic"], layer, core, reference, reference.positive_reference)
    copied_paths = {snapshot_root / relative for relative in snapshots}
    if any(Path(module.__file__).resolve() not in copied_paths for module in modules):
        raise ValueError("Unmanifested research module executed")
    if any((snapshot_root / relative).read_bytes() != payload for relative, payload in snapshots.items()):
        raise ValueError("Source changed during import")
    protocol = json.loads(snapshots[(HERE / "PROTOCOL.json").relative_to(ROOT).as_posix()])
    return training, fitting, protocol, manifest, snapshots, tip


def observed_rows(raw, normalized_noise, noise, prefix, mode):
    output = []
    for index, row in enumerate(raw):
        observed = {"u": row["u"][:prefix].copy(), "target": row["target"][:prefix].copy() + noise * normalized_noise[index]}
        if mode == "oracle":
            observed.update(x0=row["x0"].copy(), b0=row["b0"].copy())
        output.append(observed)
    return output


def forecast(training, fitting, template, vector, raw, mode, prefix, fixed_parameters, destination, report):
    inputs = [{name: row[name] for name in (("u", "x0", "b0") if mode == "oracle" else ("u",))} for row in raw]
    counts = report["counts"]
    replay = fitting.predict(training, template, vector, inputs, mode, counts, fixed_parameters)
    arrays = {name: np.stack([row[name] for row in replay]) for name in ("prediction", "mass", "x0", "b0")}
    target = np.stack([row["target"] for row in raw])
    save_arrays(destination, arrays)
    report.update({"forecast_rmse": float(np.sqrt(np.mean((arrays["prediction"][:, prefix:] - target[:, prefix:]) ** 2))),
            "clean_prefix_rmse": float(np.sqrt(np.mean((arrays["prediction"][:, :prefix] - target[:, :prefix]) ** 2))),
            "mass_error": float(np.max(np.abs(arrays["mass"] - 1.))), "counts": counts,
            "initial_state_mean_l1_error": float(np.mean(np.sum(np.abs(arrays["x0"] - np.stack([row["x0"] for row in raw])), axis=1)))})
    return report


def run_case(training, fitting, protocol, seed, level, directory, startup_seconds):
    shared_started, arrays = time.perf_counter(), {}
    noise = protocol["noise_standard_deviations"][level]
    result = {"seed": seed, "noise_std": noise, "methods": {}, "generation_counts": {}}
    generator, raw = np.random.default_rng(seed), {}
    template = training.configuration()
    teacher = training.with_parameters(template, protocol["teacher_parameters"])
    for split, number, prefix, suffix, sinusoidal in (
            ("train", protocol["train_trajectories"], protocol["train_prefix_steps"], protocol["train_forecast_steps"], False),
            ("new", protocol["new_trajectories"], protocol["calibration_steps"], protocol["new_forecast_steps"], True)):
        raw[split], result["generation_counts"][split] = training.observations(teacher, generator, number, prefix + suffix, sinusoidal)
        for name in ("u", "x0", "b0", "target", "teacher_x", "teacher_b", "teacher_e"):
            arrays[split + "_" + name] = np.stack([row[name] for row in raw[split]])
        arrays[split + "_normalized_noise"] = generator.normal(size=(number, prefix, 2))
    save_arrays(directory / "observations.npz", arrays)
    common = startup_seconds + time.perf_counter() - shared_started
    offset = (seed + level) % len(protocol["arms"])
    order = protocol["arms"][offset:] + protocol["arms"][:offset]
    result.update(common_seconds_per_arm=common, arm_order=order)
    for mode in order:
        clock = time.perf_counter()
        report = result["methods"][mode] = {"status": "rejected", "endpoint_pass": False}
        try:
            observed = observed_rows(raw["train"], arrays["train_normalized_noise"], noise, protocol["train_prefix_steps"], mode)
            specification = {name: protocol[name] for name in fitting.FIT_FIELDS}
            candidate = fitting.fit(training, template, observed, mode, specification)
            save_json(directory / (mode + "_before_forecast.json"), candidate)
            report.update(status=candidate["status"], fit_counts=candidate["counts"], fit_seconds=candidate["wall_seconds"])
            if candidate["status"] == "candidate":
                parameters = np.asarray(candidate["vector"][:5])
                report["parameters"] = parameters
                new_vector, fixed_parameters = parameters, None
                if mode == "latent":
                    observed_new = observed_rows(raw["new"], arrays["new_normalized_noise"], noise, protocol["calibration_steps"], mode)
                    calibrations, report["calibrations"] = [], []
                    for index, row in enumerate(observed_new):
                        calibration = fitting.fit(training, template, [row], mode, specification, fixed_parameters=parameters.copy())
                        calibrations.append(calibration)
                        report["calibrations"].append({"trajectory": index, "status": calibration["status"],
                            "counts": calibration["counts"], "wall_seconds": calibration["wall_seconds"]})
                        save_json(directory / f"latent_calibration{index}_before_forecast.json", calibration)
                        if calibration["status"] != "candidate":
                            raise ValueError("Independent new-trajectory calibration failed without fallback")
                    new_vector, fixed_parameters = np.concatenate([entry["vector"] for entry in calibrations]), parameters
                    report["calibration_counts"] = {name: sum(entry["counts"][name] for entry in calibrations) for name in candidate["counts"]}
                    report["calibration_seconds"] = sum(entry["wall_seconds"] for entry in calibrations)
                report["train_future"] = {"counts": fitting.counters(training)}
                forecast(training, fitting, template, candidate["vector"], raw["train"], mode,
                    protocol["train_prefix_steps"], None, directory / (mode + "_train_forecast.npz"), report["train_future"])
                report["new_future"] = {"counts": fitting.counters(training)}
                forecast(training, fitting, template, new_vector, raw["new"], mode,
                    protocol["calibration_steps"], fixed_parameters, directory / (mode + "_new_forecast.npz"), report["new_future"])
                ceiling = max(protocol["forecast_rmse_floor"], protocol["forecast_rmse_noise_multiplier"] * noise)
                report.update(rmse_ceiling=ceiling, parameter_max_error=float(np.max(np.abs(parameters - protocol["teacher_parameters"]))),
                    endpoint_pass=all(report[split]["forecast_rmse"] <= ceiling and report[split]["mass_error"] <= protocol["mass_tolerance"]
                                      for split in ("train_future", "new_future")))
        except Exception as error:
            report.update(status="rejected", endpoint_pass=False, error=type(error).__name__ + ": " + str(error),
                          partial_trace=getattr(error, "partial_trace", None))
        report["exclusive_seconds"] = time.perf_counter() - clock
        report["inclusive_seconds"] = common + report["exclusive_seconds"]
    save_json(directory / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--published-ref", required=True)
    parser.add_argument("--mode", choices=("development", "qualification"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    training, fitting, protocol, manifest, snapshots, tip = load_sources(arguments.source_commit, arguments.published_ref)
    output = arguments.output.resolve()
    if output == HERE or not output.is_relative_to(HERE):
        raise ValueError("Output must be a new descendant of this experiment directory")
    output.mkdir(parents=True, exist_ok=False)
    for relative, payload in snapshots.items():
        destination = output / "source_snapshot" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(payload)
    save_json(output / "receipt.json", {"source_commit": arguments.source_commit, "published_ref": arguments.published_ref,
        "published_tip": tip, "source_manifest": manifest, "protocol": protocol, "mode": arguments.mode,
        "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__, "platform": platform.platform(),
        "cpu_count": os.cpu_count(), "hardware_isolation": "No resource reservation; exact execution provider recorded externally.",
        "unknown_costs": ["failed-call internal work", "energy", "agent/API work", "upstream training"]})
    startup, cases = time.perf_counter() - IMPORT_STARTED, []
    for seed in protocol[arguments.mode + "_seeds"]:
        for level in range(len(protocol["noise_standard_deviations"])):
            directory = output / f"seed{seed}_level{level}"
            directory.mkdir()
            try:
                result = run_case(training, fitting, protocol, seed, level, directory, startup)
            except Exception as error:
                result = {"seed": seed, "level": level, "generation_or_persistence_error": type(error).__name__ + ": " + str(error)}
                save_json(directory / "fatal_error.json", result)
            cases.append(result)
            print(json.dumps(serial({"seed": seed, "level": level, "methods": {name: value.get("endpoint_pass", False)
                 for name, value in result.get("methods", {}).items()}, "fatal": "generation_or_persistence_error" in result})), flush=True)
    save_json(output / "summary.json", {"cases": cases, "process_wall_seconds": time.perf_counter() - IMPORT_STARTED})


if __name__ == "__main__":
    main()
