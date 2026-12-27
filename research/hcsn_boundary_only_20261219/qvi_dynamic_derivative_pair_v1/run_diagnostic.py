"""Independent differentiation/optimizer attribution diagnostic; no replacement of 7101-7103."""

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

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def json_value(value):
    if isinstance(value, (np.ndarray, np.generic)):
        return json_value(value.tolist())
    if isinstance(value, dict):
        return {name: json_value(item) for name, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    if isinstance(value, float) and not np.isfinite(value):
        return {"nonfinite": repr(value)}
    return value


def save_json(path, value):
    payload = json.dumps(json_value(value), indent=2, allow_nan=False) + "\n"
    with path.open("x") as stream:
        stream.write(payload)


def save_arrays(path, arrays):
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)


def load_sources(commit, published_ref):
    """Verify local remote-tracking publication and source bytes before research imports/RNG."""
    if len(commit) != 40 or any(character not in "0123456789abcdef" for character in commit):
        raise ValueError("exact 40-character source commit required")
    if not published_ref.startswith("refs/remotes/"):
        raise ValueError("published_ref must be a remote-tracking reference")
    subprocess.run(["git", "check-ref-format", published_ref], cwd=ROOT, check=True, capture_output=True)
    tip = subprocess.check_output(["git", "rev-parse", "--verify", published_ref], cwd=ROOT).decode().strip()
    subprocess.run(["git", "merge-base", "--is-ancestor", commit, tip], cwd=ROOT, check=True, capture_output=True)
    training_path = HERE.parent / "qvi_dynamic_v1/run_training.py"
    tree = ast.parse(training_path.read_text())
    declared = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == "SOURCE_PATHS" for target in node.targets))
    paths = {training_path, *(ROOT / relative for relative in declared)}
    paths.update(HERE / name for name in ("run_diagnostic.py", "derivative_fit.py", "test_derivative_pair.py", "PROTOCOL.json"))
    snapshots, manifest = {}, []
    for path in sorted(paths):
        if not path.resolve().is_relative_to(ROOT):
            raise ValueError("source escapes repository")
        relative = path.relative_to(ROOT).as_posix()
        actual = path.read_bytes()
        if actual != subprocess.check_output(["git", "show", f"{commit}:{relative}"], cwd=ROOT):
            raise ValueError("source differs from published commit: " + relative)
        snapshots[relative] = actual
        manifest.append({"path": relative, "bytes": len(actual), "sha256": hashlib.sha256(actual).hexdigest()})
    sys.path[:0] = [str(HERE), str(training_path.parent)]
    training, fitting = importlib.import_module("run_training"), importlib.import_module("derivative_fit")
    layer, core = training.model.modules()
    reference = layer.reference()
    modules = (training, fitting, training.model, sys.modules["test_qvi_dynamic"], layer, core, reference, reference.positive_reference)
    if any(Path(module.__file__).resolve() not in paths for module in modules):
        raise ValueError("executed research module not covered by source manifest")
    if any((ROOT / relative).read_bytes() != payload for relative, payload in snapshots.items()):
        raise ValueError("source changed while importing")
    protocol = json.loads(snapshots[(HERE / "PROTOCOL.json").relative_to(ROOT).as_posix()])
    for name in ("teacher_parameters", "initial_parameters", "bounds", "optimizer", "gradient_difference_step",
                 "gradient_absolute_tolerance", "loss_scale", "mass_tolerance"):
        if protocol[name] != training.PROTOCOL[name]:
            raise ValueError("diagnostic changes original training setting: " + name)
    return training, fitting, protocol, manifest, snapshots, tip


def run_case(training, fitting, protocol, seed, level, directory, startup_seconds):
    shared_started, arrays = time.perf_counter(), {}
    report = {"seed": seed, "noise_std": protocol["noise_standard_deviations"][level], "generation_counts": {},
              "methods": {mode: {"status": "rejected", "endpoint_pass": False} for mode in protocol["arms"]}}
    try:
        template = training.configuration()
        teacher = training.with_parameters(template, protocol["teacher_parameters"])
        generator, datasets = np.random.default_rng(seed), {}
        for split, number, steps, sinusoidal in (("train", protocol["train_trajectories"], protocol["train_steps"], False),
                                                ("heldout", protocol["heldout_trajectories"], protocol["heldout_steps"], True)):
            raw, costs = training.observations(teacher, generator, number, steps, sinusoidal)
            report["generation_counts"][split] = costs
            datasets[split] = training.learner_data(raw)
            for key in ("u", "x0", "b0", "target"):
                arrays["clean_" + split + "_" + key] = np.stack([row[key] for row in datasets[split]])
        arrays["normalized_noise"] = generator.normal(size=arrays["clean_train_target"].shape)
        for index, row in enumerate(datasets["train"]):
            row["target"] = row["target"].copy() + report["noise_std"] * arrays["normalized_noise"][index]
        for key in ("u", "x0", "b0", "target"):
            arrays["noisy_train_" + key] = np.stack([row[key] for row in datasets["train"]])
    except Exception as error:
        report["generation_failure"] = fitting.failure(error)
    save_arrays(directory / "observations.npz", arrays)
    common_seconds = startup_seconds + time.perf_counter() - shared_started
    report["common_seconds_per_arm"] = common_seconds
    order = list(protocol["arms"])
    if (seed + level) % 2:
        order.reverse()
    report["arm_order"] = order
    for mode in order:
        clock, result = time.perf_counter(), report["methods"][mode]
        if "generation_failure" not in report:
            try:
                candidate = fitting.fit(training, template, copy.deepcopy(datasets["train"]), mode,
                                        {name: protocol[name] for name in fitting.FIT_FIELDS})
                result.update(status=candidate["status"], fit_counts=candidate["counts"])
                save_json(directory / (mode + "_before_heldout.json"), candidate)
                if candidate["status"] == "candidate":
                    result["parameters"] = candidate["parameters"]
                    for split in ("train", "heldout"):
                        counts = training.counters()
                        result[split] = {"counts": counts}
                        replay = training.objective(template, candidate["parameters"], datasets[split], counts)
                        target = np.stack([row["target"] for row in datasets[split]])
                        rmse = float(np.sqrt(np.mean((replay["predictions"] - target) ** 2)))
                        mass_error = float(np.max(np.abs(replay["mass"] - 1.)))
                        result[split].update(rmse=rmse, mass_error=mass_error)
                        save_arrays(directory / (mode + "_" + split + "_predictions.npz"),
                                    {"predictions": replay["predictions"], "mass": replay["mass"]})
                    ceiling = max(protocol["holdout_rmse_floor"], protocol["holdout_rmse_noise_multiplier"] * report["noise_std"])
                    result.update(rmse_ceiling=ceiling, endpoint_pass=bool(result["heldout"]["rmse"] <= ceiling
                                  and result["heldout"]["mass_error"] <= protocol["mass_tolerance"]))
            except Exception as error:
                result.update(status="rejected", endpoint_pass=False, failure=fitting.failure(error))
        result.update(exclusive_seconds=time.perf_counter() - clock)
        result["inclusive_seconds"] = common_seconds + result["exclusive_seconds"]
    save_json(directory / "result.json", report)
    return report


def summary(cases, protocol, expected_seeds):
    rows = []
    for noise in protocol["noise_standard_deviations"]:
        selected = [case for case in cases if case["noise_std"] == noise]
        complete = sorted(case["seed"] for case in selected) == sorted(expected_seeds)
        totals = {mode: sum(case["methods"][mode]["inclusive_seconds"] for case in selected) for mode in protocol["arms"]}
        passes = {mode: sum(case["methods"][mode]["endpoint_pass"] for case in selected) for mode in protocol["arms"]}
        qualified = complete and bool(selected) and all(passes[mode] == len(selected) for mode in protocol["arms"])
        rows.append({"noise_std": noise, "cases": len(selected), "complete": complete, "endpoint_passes": passes,
                     "inclusive_seconds": totals, "matched_quality_reverse_over_forward": (
                         totals["reverse"] / totals["forward"] if qualified and totals["forward"] > 0 else None)})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--published-ref", required=True)
    parser.add_argument("--mode", choices=("development", "qualification"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    training, fitting, protocol, manifest, snapshots, tip = load_sources(arguments.source_commit, arguments.published_ref)
    output = arguments.output.resolve()
    if not output.is_relative_to(HERE) or output == HERE:
        raise ValueError("output must be a new directory below this independent diagnostic directory")
    output.mkdir(parents=True, exist_ok=False)
    for relative, payload in snapshots.items():
        destination = output / "source_snapshot" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(payload)
    save_json(output / "receipt.json", {"source_commit": arguments.source_commit, "published_ref": arguments.published_ref,
        "published_tip": tip, "publication_scope": "Local remote-tracking reachability; no online freshness assertion.",
        "source_manifest": manifest, "protocol": protocol, "mode": arguments.mode, "python": sys.version,
        "numpy": np.__version__, "scipy": scipy.__version__, "platform": platform.platform(), "processor": platform.processor(),
        "cpu_count": os.cpu_count(), "executable": sys.executable,
        "thread_environment": {name: os.environ.get(name) for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS")},
        "unknown_costs": ["failed-call internal work", "agent/API costs", "energy", "upstream training"],
        "hardware_isolation": "Sequential local CPU; no reserved hardware."})
    startup_seconds, cases = time.perf_counter() - IMPORT_STARTED, []
    seeds = protocol[arguments.mode + "_seeds"]
    for seed in seeds:
        for level in range(len(protocol["noise_standard_deviations"])):
            directory = output / f"seed{seed}_level{level}"
            directory.mkdir()
            cases.append(run_case(training, fitting, protocol, seed, level, directory, startup_seconds))
            print(json.dumps({"seed": seed, "level": level, "status": {mode: cases[-1]["methods"][mode]["status"]
                                                                      for mode in protocol["arms"]}}), flush=True)
    save_json(output / "summary.json", {"rows": summary(cases, protocol, seeds),
                                      "process_wall_seconds": time.perf_counter() - IMPORT_STARTED})


if __name__ == "__main__":
    main()
