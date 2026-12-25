"""Independent arithmetic admission of explicit unknown-state v2 case directories."""

import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

import numpy as np


SOURCE_COMMIT = "8ed2a476e0b334a78713bdf7a38d16776d40b95e"
SOURCE_DIRECTORY = "research/hcsn_boundary_only_20261219/qvi_unknown_state_v1"
BASE_COUNTS = ("forward_trajectories", "reverse_trajectories", "scalar_qvi_solves",
               "scalar_root_iterations", "finite_cell_steps", "local_adjoint_steps")
COUNT_NAMES = BASE_COUNTS + ("gradient_evaluations", "loss_evaluations", "optimizer_calls")
SCOPE = ["No fitter, model, optimizer or experimental RNG is imported or executed; pure inspection does not attest source identity.",
         "Selected prefix losses and forecast diagnostics are recomputed from saved arrays.",
         "Other endpoint/history losses and QA probes are checked for consistency, not independently simulated.",
         "Selection records are linked to outputs; execution chronology and absence of unrecorded label access are not proven.",
         "Successful trace work and cost sums are checked; failed-call internal work is unknown, and root iterations/durations remain reported measurements.",
         "Pairing is checked only among supplied levels; Gaussian distribution, provider identity and execution provenance require separate evidence."]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def numeric(value, shape=None):
    array = np.asarray(value)
    require(array.dtype.kind in "fiu" and np.isfinite(array).all(), "nonfinite or nonnumeric evidence")
    require(shape is None or array.shape == shape, "array shape differs: " + str((array.shape, shape)))
    return array.astype(float, copy=False)


def close(actual, expected, label):
    expected = numeric(expected)
    require(np.allclose(numeric(actual, expected.shape), expected, rtol=2e-12, atol=1e-15), label)


def scalar(value):
    return float(numeric(value, ()))


def load_json(path):
    return json.loads(Path(path).read_text())


def load_arrays(path):
    with Path(path).open("rb") as stream, np.load(stream, allow_pickle=False) as packed:
        require(len(packed.files) == len(set(packed.files)), "duplicate array fields")
        return {name: numeric(packed[name]) for name in packed.files}


def summed_counts(records):
    return {name: sum(record.get(name, 0) for record in records) for name in COUNT_NAMES}


def check_work(record, steps, forward=None, evaluations=None):
    require(set(record) in (set(BASE_COUNTS), set(COUNT_NAMES)), "counter fields differ")
    require(all(type(value) is int and value >= 0 for value in record.values()), "invalid counters")
    counters = summed_counts([record])
    require(counters["scalar_qvi_solves"] == counters["finite_cell_steps"] ==
            3 * steps * counters["forward_trajectories"], "successful forward work differs")
    require(counters["local_adjoint_steps"] == 3 * steps * counters["reverse_trajectories"], "reverse work differs")
    if forward is not None:
        require(counters["forward_trajectories"] == forward and counters["reverse_trajectories"] == 0 and
                all(counters[name] == 0 for name in COUNT_NAMES[6:]), "generation/forecast work differs")
    if evaluations is not None:
        trajectories, gradients, losses, optimizers = evaluations
        require([counters[name] for name in COUNT_NAMES[6:]] == [gradients, losses, optimizers], "evaluation counts differ")
        require(counters["forward_trajectories"] == trajectories * (gradients + losses) and
                counters["reverse_trajectories"] == trajectories * gradients, "evaluation trace counts differ")
    return counters


def decode_initial(vector):
    vector, blocks, offset = numeric(vector, (20,)), [], 0
    for size in (6, 7, 8):
        logits = np.concatenate((vector[offset:offset + size - 1], [0.]))
        weights = np.exp(logits - logits.max())
        blocks.append(weights / weights.sum())
        offset += size - 1
    return np.concatenate(blocks), np.concatenate((vector[-2:], [.6]))


def check_fit(record, protocol, mode, trajectories, steps, frozen=None):
    shared = 5 if frozen is None else 0
    width = shared + (20 * trajectories if mode == "latent" else 0)
    state_bounds = [protocol["logit_bounds"]] * 18 + [protocol["boundary_bounds"]] * 2
    bounds = numeric((protocol["bounds"] if shared else []) + (state_bounds * trajectories if mode == "latent" else []), (width, 2))
    def bounded(value):
        vector = numeric(value, (width,))
        require(np.all(vector >= bounds[:, 0]) and np.all(vector <= bounds[:, 1]), "fit vector outside bounds")
        return vector
    require(record["mode"] == mode and record["gradient_free"] is False and
            record["teacher_initial_state_access"] is (mode == "oracle"), "fit access metadata differs")
    require(record["fixed_parameters"] is None if frozen is None else
            np.array_equal(numeric(record["fixed_parameters"], (5,)), frozen), "calibration frozen weights differ")
    attempts, quality = record["attempts"], record["gradient_qa"]
    require(len(attempts) == 2 and quality["status"] in ("passed", "rejected"), "two starts or QA status missing")
    quality_counts = check_work(quality["counts"], steps)
    if "probes" in quality:
        require(len(quality["probes"]) == protocol["gradient_qa_directions"], "QA probe count differs")
        maximum = max(abs(scalar(probe["analytic"]) - scalar(probe["central_difference"])) for probe in quality["probes"])
        close(quality["maximum_error"], maximum, "QA maximum error differs")
        require((quality["status"] == "passed") == (maximum <= protocol["gradient_absolute_tolerance"]), "QA tolerance disagrees")
        require(scalar(quality["loss"]) >= 0, "negative QA loss")
        check_work(quality["counts"], steps, evaluations=(trajectories, 1, 2 * len(quality["probes"]), 0))
    else:
        require(quality["status"] == "rejected" and isinstance(quality.get("error"), str), "unexplained QA rejection")
    for index, attempt in enumerate(attempts):
        initialization = protocol["state_initializations"][index]
        local = [initialization["logit"]] * 18 + [initialization["boundary"]] * 2
        expected = (protocol["initial_parameters"][index] if shared else []) + (local * trajectories if mode == "latent" else [])
        require(np.array_equal(bounded(attempt["initial_vector"]), expected), "declared start differs")
        counts, history = check_work(attempt["counts"], steps), attempt["history"]
        require(attempt["status"] in ("candidate", "rejected", "not_run"), "unknown attempt status")
        require((attempt["status"] == "not_run") == (quality["status"] == "rejected"), "optimizer ran after rejected QA")
        for entry_index, entry in enumerate(history):
            bounded(entry["vector"])
            if "loss" in entry:
                require(scalar(entry["loss"]) >= 0, "negative history loss")
                numeric(entry["gradient"], (width,))
            else:
                require(attempt["status"] == "rejected" and entry_index == len(history) - 1, "incomplete successful history")
        if history:
            require(np.array_equal(history[0]["vector"], expected), "first evaluation differs from start")
            if index == 0 and "loss" in quality and "loss" in history[0]:
                close(quality["loss"], history[0]["loss"], "QA/start loss differs")
        if attempt["status"] == "candidate":
            endpoint = bounded(attempt["vector"])
            require(type(attempt["optimizer_success"]) is bool and type(attempt["iterations"]) is int and
                    0 <= attempt["iterations"] <= protocol["optimizer"]["maxiter"], "optimizer metadata invalid")
            require(type(attempt["nfev"]) is int and type(attempt["njev"]) is int and
                    attempt["nfev"] == attempt["njev"] == len(history), "optimizer evaluation history differs")
            check_work(attempt["counts"], steps, evaluations=(trajectories, len(history), 1, 1))
            matches = [entry for entry in history if np.array_equal(entry["vector"], endpoint)]
            require(bool(matches) and scalar(attempt["train_loss"]) >= 0, "endpoint missing from history")
            close(attempt["train_loss"], matches[-1]["loss"], "endpoint loss changed")
        elif attempt["status"] == "not_run":
            require(not history and not any(counts.values()), "unrun start charged work")
        else:
            require(isinstance(attempt.get("error"), str) and counts["optimizer_calls"] == 1, "unexplained attempted rejection")
        require(scalar(attempt["wall_seconds"]) >= 0, "negative attempt time")
    check_work(record["counts"], steps)
    require(record["counts"] == summed_counts([quality_counts] + [attempt["counts"] for attempt in attempts]), "fit count sum differs")
    require(scalar(quality["wall_seconds"]) >= 0 and scalar(record["wall_seconds"]) + 1e-9 >=
            quality["wall_seconds"] + sum(attempt["wall_seconds"] for attempt in attempts), "fit time omits stages")
    candidates = [index for index, attempt in enumerate(attempts) if attempt["status"] == "candidate"]
    if not candidates:
        require(record["status"] == "rejected" and record["vector"] is None and "selected_attempt" not in record, "rejected fit selected a vector")
        return record
    selected = min(candidates, key=lambda index: attempts[index]["train_loss"])
    require(record["status"] == "candidate" and type(record["selected_attempt"]) is int and
            record["selected_attempt"] == selected, "minimum prefix loss did not select candidate")
    require(np.array_equal(bounded(record["vector"]), attempts[selected]["vector"]), "selected vector changed")
    close(record["train_loss"], attempts[selected]["train_loss"], "selected loss changed")
    return record


def observations(directory, protocol):
    arrays, shapes = load_arrays(directory / "observations.npz"), {}
    for split, number, prefix, suffix in (("train", protocol["train_trajectories"], protocol["train_prefix_steps"], protocol["train_forecast_steps"]),
                                         ("new", protocol["new_trajectories"], protocol["calibration_steps"], protocol["new_forecast_steps"])):
        total = prefix + suffix
        dimensions = {"u": (number, total, 3), "x0": (number, 21), "b0": (number, 3), "target": (number, total, 2),
                      "teacher_x": (number, total + 1, 21), "teacher_b": (number, total + 1, 3),
                      "teacher_e": (number, total, 3), "normalized_noise": (number, prefix, 2)}
        for name, shape in dimensions.items():
            key = split + "_" + name
            numeric(arrays[key], shape)
            shapes[key] = shape
        close(arrays[split + "_x0"], arrays[split + "_teacher_x"][:, 0], "teacher initial state disagrees")
        close(arrays[split + "_b0"], arrays[split + "_teacher_b"][:, 0], "teacher initial boundary disagrees")
        require(np.array_equal(arrays[split + "_target"], arrays[split + "_teacher_e"][:, :, 1:]), "teacher target differs")
        require(np.all(arrays[split + "_teacher_x"] >= 0) and np.all(arrays[split + "_teacher_e"] >= 0), "negative teacher mass")
        for start, stop in ((0, 6), (6, 13), (13, 21)):
            close(arrays[split + "_teacher_x"][:, :, start:stop].sum(axis=2), np.ones((number, total + 1)), "teacher cell mass differs")
    require(set(arrays) == set(shapes), "observation fields differ")
    return arrays


def check_forecast(directory, mode, split, report, arrays, protocol, states, boundaries):
    saved = load_arrays(directory / f"{mode}_{split}_forecast.npz")
    target = arrays[split + "_target"]
    number, total, _channels = target.shape
    prefix = protocol["train_prefix_steps" if split == "train" else "calibration_steps"]
    require(set(saved) == {"prediction", "mass", "x0", "b0"}, "forecast fields differ")
    prediction = numeric(saved["prediction"], target.shape)
    masses = numeric(saved["mass"], (number, total + 1, 3))
    close(saved["x0"], states, "saved forecast initial state differs from selected vector")
    close(saved["b0"], boundaries, "saved forecast boundary differs from selected vector")
    require(np.all(prediction >= 0) and np.all(masses >= 0), "negative forecast mass")
    close(masses[:, 0], np.stack([states[:, start:stop].sum(axis=1) for start, stop in ((0, 6), (6, 13), (13, 21))], axis=1), "initial mass differs")
    metrics = {"forecast_rmse": float(np.sqrt(np.mean((prediction[:, prefix:] - target[:, prefix:]) ** 2))),
               "clean_prefix_rmse": float(np.sqrt(np.mean((prediction[:, :prefix] - target[:, :prefix]) ** 2))),
               "mass_error": float(np.max(np.abs(masses - 1.))),
               "initial_state_mean_l1_error": float(np.mean(np.sum(np.abs(states - arrays[split + "_x0"]), axis=1)))}
    for name, value in metrics.items():
        close(report[name], value, "forecast metric differs: " + name)
    check_work(report["counts"], total, forward=number)
    return metrics, prediction[:, :prefix]


def rejected_arm(directory, mode, report, fits, phase):
    require(report["status"] == "rejected" and report["endpoint_pass"] is False, "recorded rejection reported as success")
    require(all(not (directory / f"{mode}_{split}_forecast.npz").exists() and split + "_future" not in report
                for split in ("train", "new")), "rejected fit/calibration has later predictions")
    require(scalar(report["exclusive_seconds"]) + 1e-9 >= sum(entry["wall_seconds"] for entry in fits), "rejection time omits fitting")
    return {"scientific_gate_pass": False, "scientific_decision_complete": True, "failure_phase": phase,
            "prediction_coverage": "not_produced", "raw_prefix_loss_checked": False,
            "fit_seconds": fits[0]["wall_seconds"], "known_calibration_seconds": sum(entry["wall_seconds"] for entry in fits[1:]),
            "counts": summed_counts([entry["counts"] for entry in fits])}


def inspect_arm(directory, mode, report, case, arrays, protocol):
    number, prefix = protocol["train_trajectories"], protocol["train_prefix_steps"]
    retained = load_json(directory / f"{mode}_before_forecast.json")
    require(report["status"] in ("candidate", "rejected") and type(report["endpoint_pass"]) is bool, "invalid arm status")
    if retained["status"] == "rejected":
        require(report["status"] == "rejected" and report["endpoint_pass"] is False, "rejected fit reported as success")
    fitted = check_fit(retained, protocol, mode, number, prefix)
    check_work(report["fit_counts"], prefix)
    require(report["fit_counts"] == fitted["counts"], "reported fit counts differ")
    close(report["fit_seconds"], fitted["wall_seconds"], "reported fit time differs")
    if fitted["status"] == "rejected":
        require("parameters" not in report and (mode != "latent" or not list(directory.glob("latent_calibration*_before_forecast.json"))), "rejected fit has later state selection")
        return rejected_arm(directory, mode, report, [fitted], "fit")
    parameters = numeric(fitted["vector"])[:5]
    require(np.array_equal(numeric(report["parameters"], (5,)), parameters), "parameters changed after selection")
    calibrations = []
    if mode == "latent":
        for index in range(protocol["new_trajectories"]):
            calibrated = check_fit(load_json(directory / f"latent_calibration{index}_before_forecast.json"), protocol,
                                   mode, 1, protocol["calibration_steps"], parameters)
            calibrations.append(calibrated)
            item = report["calibrations"][index]
            check_work(item["counts"], protocol["calibration_steps"])
            require(type(item["trajectory"]) is int and item["trajectory"] == index and item["status"] == calibrated["status"] and
                    item["counts"] == calibrated["counts"], "calibration report differs")
            close(item["wall_seconds"], calibrated["wall_seconds"], "calibration time differs")
            if calibrated["status"] == "rejected":
                require(len(report["calibrations"]) == index + 1 and isinstance(report.get("error"), str) and
                        "calibration_counts" not in report and "calibration_seconds" not in report and
                        all(not (directory / f"latent_calibration{later}_before_forecast.json").exists()
                            for later in range(index + 1, protocol["new_trajectories"])), "calibration rejection did not stop independently")
                return rejected_arm(directory, mode, report, [fitted, *calibrations], f"calibration[{index}]")
        check_work(report["calibration_counts"], protocol["calibration_steps"])
        require(len(report["calibrations"]) == len(calibrations) and report["calibration_counts"] ==
                summed_counts([entry["counts"] for entry in calibrations]), "calibration count sum differs")
        close(report["calibration_seconds"], sum(entry["wall_seconds"] for entry in calibrations), "calibration time sum differs")
    diagnostics = {}
    for split in ("train", "new"):
        count = len(arrays[split + "_x0"])
        if mode == "oracle":
            states, boundaries = arrays[split + "_x0"], arrays[split + "_b0"]
        else:
            vectors = ([fitted["vector"][5 + 20 * index:25 + 20 * index] for index in range(count)] if split == "train"
                       else [entry["vector"] for entry in calibrations]) if mode == "latent" else [[0.] * 18 + [.6, .6]] * count
            decoded = [decode_initial(vector) for vector in vectors]
            states, boundaries = np.stack([entry[0] for entry in decoded]), np.stack([entry[1] for entry in decoded])
        diagnostics[split], prediction = check_forecast(directory, mode, split, report[split + "_future"], arrays, protocol, states, boundaries)
        observed = arrays[split + "_target"][:, :prediction.shape[1]] + case["noise_std"] * arrays[split + "_normalized_noise"]
        losses = .5 * np.mean((prediction - observed) ** 2, axis=(1, 2)) / protocol["loss_scale"] ** 2
        diagnostics[split]["noisy_prefix_loss"] = float(losses.mean())
        if split == "train":
            close(fitted["train_loss"], losses.mean(), "selected training loss disagrees with raw prefix")
        elif mode == "latent":
            for index, calibrated in enumerate(calibrations):
                close(calibrated["train_loss"], losses[index], "selected calibration loss disagrees with raw prefix")
    ceiling = max(protocol["forecast_rmse_floor"], protocol["forecast_rmse_noise_multiplier"] * case["noise_std"])
    passed = all(item["forecast_rmse"] <= ceiling and item["mass_error"] <= protocol["mass_tolerance"] for item in diagnostics.values())
    require(report["status"] == "candidate" and report["endpoint_pass"] is passed, "scientific gate disagrees")
    close(report["rmse_ceiling"], ceiling, "gate ceiling differs")
    close(report["parameter_max_error"], np.max(np.abs(parameters - numeric(protocol["teacher_parameters"], (5,)))), "parameter error differs")
    require(scalar(report["exclusive_seconds"]) + 1e-9 >= fitted["wall_seconds"] + sum(entry["wall_seconds"] for entry in calibrations), "arm time omits fitting")
    counts = summed_counts([fitted["counts"], *[entry["counts"] for entry in calibrations], report["train_future"]["counts"], report["new_future"]["counts"]])
    return {"scientific_gate_pass": passed, "scientific_decision_complete": True,
            "fit_seconds": fitted["wall_seconds"], "known_calibration_seconds": sum(entry["wall_seconds"] for entry in calibrations),
            "prediction_coverage": "complete", "raw_prefix_loss_checked": True, "metrics": diagnostics, "counts": counts}


def inspect_case(case_dir, protocol):
    """Read one explicit case without a model oracle or external receipt dependency."""
    directory = Path(case_dir)
    result = {"case_dir": str(directory), "evidence_status": "valid", "arms": {}, "issues": [], "scope": SCOPE}
    try:
        require(protocol["schema"] == "hcsn.unknown-state.prefix-forecast.v2", "unsupported protocol")
        case, arrays = load_json(directory / "result.json"), observations(directory, protocol)
        require(type(case["seed"]) is int and case["seed"] in protocol["development_seeds"] + protocol["qualification_seeds"], "undeclared case seed")
        noise = scalar(case["noise_std"])
        require(noise in protocol["noise_standard_deviations"], "undeclared noise level")
        level = protocol["noise_standard_deviations"].index(noise)
        arms = protocol["arms"]
        offset = (case["seed"] + level) % len(arms)
        require(case["arm_order"] == arms[offset:] + arms[:offset] and set(case["methods"]) == set(arms), "arm set/order differs")
        require(scalar(case["common_seconds_per_arm"]) >= 0, "negative common time")
        require(set(case["generation_counts"]) == {"train", "new"}, "generation counter splits differ")
        result.update(seed=case["seed"], level=level, noise_std=noise,
                      pairing_fingerprints={name: hashlib.sha256(value.tobytes()).hexdigest() for name, value in arrays.items()})
        for split in ("train", "new"):
            check_work(case["generation_counts"][split], arrays[split + "_target"].shape[1], forward=len(arrays[split + "_x0"]))
        for mode in arms:
            report = case["methods"][mode]
            close(report["inclusive_seconds"], scalar(report["exclusive_seconds"]) + case["common_seconds_per_arm"], "inclusive cost addition differs")
            result["arms"][mode] = inspect_arm(directory, mode, report, case, arrays, protocol)
            result["arms"][mode].update(exclusive_seconds=scalar(report["exclusive_seconds"]),
                                       inclusive_seconds=scalar(report["inclusive_seconds"]))
        result["counted_work"] = summed_counts(list(case["generation_counts"].values()) + [entry["counts"] for entry in result["arms"].values()])
        result["stage_seconds_once"] = case["common_seconds_per_arm"] + sum(case["methods"][mode]["exclusive_seconds"] for mode in arms)
    except FileNotFoundError as error:
        result.update(evidence_status="incomplete", issues=[str(error)])
    except (ValueError, KeyError, TypeError, IndexError, OSError, EOFError, zipfile.BadZipFile) as error:
        result.update(evidence_status="invalid", issues=[str(error)])
    try:
        result["raw_files"] = [{"name": path.name, "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                               for path in sorted(directory.iterdir()) if path.is_file() and path.suffix in (".json", ".npz")] if directory.is_dir() else []
    except OSError as error:
        result.update(evidence_status="invalid", raw_files=[])
        result["issues"].append("raw inventory unreadable: " + str(error))
    return result


def inspect_cases(case_dirs, protocol):
    reports, groups, identities = [inspect_case(directory, protocol) for directory in case_dirs], {}, set()
    for report in reports:
        if "pairing_fingerprints" not in report:
            continue
        identity = (report["seed"], report["level"])
        previous = groups.setdefault(report["seed"], report)
        if identity in identities or previous["pairing_fingerprints"] != report["pairing_fingerprints"]:
            report["evidence_status"] = "invalid"
            report["issues"].append("duplicate case or unpaired cross-level observations/noise")
        identities.add(identity)
    status = "invalid" if any(report["evidence_status"] == "invalid" for report in reports) else (
        "incomplete" if not reports or any(report["evidence_status"] == "incomplete" for report in reports) else "valid")
    return {"schema": "hcsn.unknown-state.raw-evidence.v1", "evidence_status": status, "scope": SCOPE, "cases": reports, "collection_runtime_seconds": None,
            "numeric_comparison": {"rtol": 2e-12, "atol": 1e-15, "frozen_weights": "exact"},
            "supplied_levels": {str(seed): sorted(level for case_seed, level in identities if case_seed == seed) for seed in groups}}


def verify_source(commit, snapshot_root, manifest, repository):
    """Bind snapshot bytes to locally available frozen Git objects, without imports."""
    require(commit == SOURCE_COMMIT, "unexpected science source commit")
    def committed(relative):
        return subprocess.check_output(["git", "show", f"{commit}:{relative}"], cwd=repository)
    training_path = "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/run_training.py"
    tree = ast.parse(committed(training_path))
    paths = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign) and
                 any(isinstance(target, ast.Name) and target.id == "SOURCE_PATHS" for target in node.targets))
    expected = set(paths) | {SOURCE_DIRECTORY + "/" + name for name in ("run_forecast.py", "latent_fit.py", "test_latent_fit.py", "PROTOCOL.json")}
    if isinstance(manifest, dict) and "source_commit" in manifest:
        require(manifest["source_commit"] == commit, "manifest commit differs")
    records = manifest["source_manifest"] if isinstance(manifest, dict) else manifest
    require(len(records) == len(expected) and {record["path"] for record in records} == expected, "source manifest coverage differs")
    for record in records:
        relative = record["path"]
        payload = (Path(snapshot_root) / relative).read_bytes()
        require(payload == committed(relative), "snapshot differs from frozen Git source: " + relative)
        require(record["bytes"] == len(payload) and record["sha256"] == hashlib.sha256(payload).hexdigest(), "snapshot manifest identity differs")
    return json.loads(committed(SOURCE_DIRECTORY + "/PROTOCOL.json"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-dirs", nargs="+", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--snapshot-root", type=Path, required=True)
    parser.add_argument("--source-repository", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args(argv)
    try:
        protocol = verify_source(arguments.source_commit, arguments.snapshot_root, load_json(arguments.source_manifest), arguments.source_repository)
        if arguments.receipt:
            receipt = load_json(arguments.receipt)
            require(receipt["source_commit"] == arguments.source_commit and receipt["protocol"] == protocol, "receipt identity differs")
        analysis = inspect_cases(arguments.case_dirs, protocol)
        if arguments.receipt and "mode" in receipt:
            require(receipt["mode"] in ("development", "qualification") and
                    all(report["seed"] in protocol[receipt["mode"] + "_seeds"] for report in analysis["cases"] if "seed" in report), "receipt mode/seed differs")
        analysis["source_identity"] = {"status": "verified_against_local_git", "commit": arguments.source_commit}
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
        analysis = {"evidence_status": "invalid", "source_identity": {"status": "rejected"}, "issues": [str(error)], "scope": SCOPE}
    analysis["collector_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    analysis["collection_runtime_seconds"] = None
    with arguments.output.open("x") as stream:
        json.dump(analysis, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return 0 if analysis["evidence_status"] == "valid" else 2


if __name__ == "__main__":
    raise SystemExit(main())
