"""Read-only verification of paired differentiation runs and complete raw archives."""

import argparse
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np

from collect_noise_evidence import close, load_json, require


MODES = ("forward", "reverse")


def finite(values, name, shape=None):
    array = np.asarray(values)
    require(array.dtype.kind in "fiu" and np.isfinite(array).all(), name + " not finite numeric")
    require(shape is None or array.shape == shape, name + " shape")
    return array


def check_observations(directory, protocol, noise, previous):
    with np.load(directory / "observations.npz", allow_pickle=False) as packed:
        arrays = {name: packed[name] for name in packed.files}
    expected = {prefix + "_" + name for prefix in ("clean_train", "clean_heldout", "noisy_train")
                for name in ("u", "x0", "b0", "target")}
    require(set(arrays) == expected | {"normalized_noise"}, "observation keys")
    for name, values in arrays.items():
        finite(values, name)
    for split in ("train", "heldout"):
        number, steps = protocol[split + "_trajectories"], protocol[split + "_steps"]
        prefix = "clean_" + split
        finite(arrays[prefix + "_u"], "inputs", (number, steps, 3))
        finite(arrays[prefix + "_target"], "targets", (number, steps, 2))
        finite(arrays[prefix + "_b0"], "boundaries", (number, 3))
        state = arrays[prefix + "_x0"]
        require(state.ndim == 2 and state.shape[0] == number and state.shape[1] > 0, "initial state shape")
    for name in ("u", "x0", "b0"):
        require(np.array_equal(arrays["noisy_train_" + name], arrays["clean_train_" + name]), "learner inputs changed")
    expected_target = arrays["clean_train_target"] + noise * arrays["normalized_noise"]
    require(np.array_equal(expected_target, arrays["noisy_train_target"]), "noise realization changed")
    require(arrays["normalized_noise"].shape == arrays["clean_train_target"].shape, "noise shape")
    if previous is not None:
        for name in (expected | {"normalized_noise"}) - {"noisy_train_target"}:
            require(np.array_equal(arrays[name], previous[name]), "cross-level pairing changed: " + name)
    return arrays


def check_counts(counts):
    expected = {"gradient_evaluations", "loss_evaluations", "forward_trajectories", "optimizer_calls",
                "tangent_trajectories", "reverse_trajectories", "scalar_qvi_solves", "scalar_root_iterations",
                "finite_cell_steps", "local_adjoint_steps", "local_tangent_steps"}
    require(isinstance(counts, dict) and set(counts) == expected, "operation count schema")
    require(all(isinstance(value, int) and not isinstance(value, bool) and value >= 0
                for value in counts.values()), "invalid operation count")


def check_fit(candidate, mode, protocol):
    require(candidate["mode"] == mode and not candidate["gradient_free"] and not candidate["gpt_wsp"], "fit identity")
    attempts, qa = candidate["attempts"], candidate["gradient_qa"]
    starts, bounds = np.asarray(protocol["initial_parameters"]), np.asarray(protocol["bounds"])
    require(len(attempts) == len(starts), "missing optimizer attempt")
    check_counts(candidate["counts"])
    check_counts(qa["counts"])
    require(np.isfinite(qa["wall_seconds"]) and qa["wall_seconds"] >= 0, "QA time")
    require(qa["status"] in ("passed", "rejected"), "QA status")
    if "analytic" in qa:
        analytic = finite(qa["analytic"], "analytic gradient", (5,))
        differences = finite(qa["finite_difference"], "FD gradient", (5,))
        error = float(np.max(np.abs(analytic - differences)))
        close(qa["maximum_error"], error, "QA error")
        require((qa["status"] == "passed") == (error <= protocol["gradient_absolute_tolerance"]), "QA decision")
    else:
        require(qa["status"] == "rejected", "missing passed QA evidence")
    if qa["status"] == "passed":
        number = protocol["train_trajectories"]
        expected = {"gradient_evaluations": 1, "loss_evaluations": 10,
                    "forward_trajectories": 11 * number, "optimizer_calls": 0,
                    "tangent_trajectories": 5 * number if mode == "forward" else 0,
                    "reverse_trajectories": number if mode == "reverse" else 0}
        local_steps = 3 * protocol["train_steps"]
        expected.update({"scalar_qvi_solves": 11 * number * local_steps,
                         "finite_cell_steps": 11 * number * local_steps,
                         "local_adjoint_steps": number * local_steps if mode == "reverse" else 0,
                         "local_tangent_steps": 5 * number * local_steps if mode == "forward" else 0})
        require(all(qa["counts"][key] == value for key, value in expected.items()), "asymmetric QA work")
    for index, attempt in enumerate(attempts):
        require(attempt["status"] in ("candidate", "rejected", "not_run"), "attempt status")
        require(attempt["start_index"] == index and np.array_equal(attempt["initial_parameters"], starts[index]), "start identity")
        check_counts(attempt["counts"])
        require(np.isfinite(attempt["wall_seconds"]) and attempt["wall_seconds"] >= 0, "attempt time")
        if qa["status"] != "passed":
            require(attempt["status"] == "not_run" and not any(attempt["counts"].values()), "optimizer ran after rejected QA")
        require(attempt["counts"]["gradient_evaluations"] == len(attempt["history"]), "gradient history count")
        for observation in attempt["history"]:
            parameters = finite(observation["parameters"], "history parameters", (5,))
            finite(observation["gradient"], "history gradient", (5,))
            finite(observation["loss"], "history loss", ())
            require(np.all(parameters >= bounds[:, 0]) and np.all(parameters <= bounds[:, 1])
                    and observation["loss"] >= 0, "history domain")
        if attempt["status"] == "candidate":
            parameters = finite(attempt["parameters"], "candidate", (5,))
            require(np.all(parameters >= bounds[:, 0]) and np.all(parameters <= bounds[:, 1]), "candidate bounds")
            finite(attempt["train_loss"], "training loss", ())
            require(attempt["train_loss"] >= 0 and attempt["nfev"] == len(attempt["history"]), "optimizer evaluation count")
            number, evaluations = protocol["train_trajectories"], attempt["nfev"]
            expected = {"loss_evaluations": 1, "optimizer_calls": 1, "forward_trajectories": number * (evaluations + 1),
                        "tangent_trajectories": 5 * number * evaluations if mode == "forward" else 0,
                        "reverse_trajectories": number * evaluations if mode == "reverse" else 0}
            local_steps = 3 * protocol["train_steps"]
            expected.update({"scalar_qvi_solves": number * (evaluations + 1) * local_steps,
                             "finite_cell_steps": number * (evaluations + 1) * local_steps,
                             "local_adjoint_steps": number * evaluations * local_steps if mode == "reverse" else 0,
                             "local_tangent_steps": 5 * number * evaluations * local_steps if mode == "forward" else 0})
            require(all(attempt["counts"][key] == value for key, value in expected.items()), "candidate work accounting")
    for name, total in candidate["counts"].items():
        require(total == qa["counts"][name] + sum(attempt["counts"][name] for attempt in attempts), "aggregate work count")
    available = [index for index, attempt in enumerate(attempts) if attempt["status"] == "candidate"]
    if available:
        selected = min(available, key=lambda index: attempts[index]["train_loss"])
        require(candidate["status"] == "candidate" and candidate["selected_attempt"] == selected, "selection differs from training loss")
        require(np.array_equal(candidate["parameters"], attempts[selected]["parameters"]), "selected parameters")
        close(candidate["train_loss"], attempts[selected]["train_loss"], "selected loss")
    else:
        require(candidate["status"] == "rejected" and candidate["parameters"] is None, "rejected fit has candidate")
    total_time = qa["wall_seconds"] + sum(attempt["wall_seconds"] for attempt in attempts)
    require(np.isfinite(candidate["wall_seconds"]) and candidate["wall_seconds"] >= total_time, "fit time omits attempts")


def check_method(directory, mode, result, arrays, protocol, noise, common):
    require(result["status"] in ("candidate", "rejected"), "workflow status")
    exclusive, inclusive = result["exclusive_seconds"], result["inclusive_seconds"]
    require(np.isfinite(exclusive) and exclusive >= 0, "exclusive time")
    close(inclusive, common + exclusive, "inclusive cost arithmetic")
    candidate_path = directory / (mode + "_before_heldout.json")
    candidate = load_json(candidate_path) if candidate_path.exists() else None
    if candidate is not None:
        check_fit(candidate, mode, protocol)
        require(candidate["counts"] == result["fit_counts"], "fit counters changed")
        require(candidate["wall_seconds"] <= exclusive, "fit work missing from arm cost")
    if result["status"] != "candidate":
        require(not result["endpoint_pass"], "rejected workflow passes")
        return candidate
    require(candidate is not None and candidate["status"] == "candidate", "candidate not persisted")
    require(np.array_equal(result["parameters"], candidate["parameters"]), "parameters changed after heldout")
    for split in ("train", "heldout"):
        with np.load(directory / f"{mode}_{split}_predictions.npz", allow_pickle=False) as packed:
            require(set(packed.files) == {"predictions", "mass"}, "prediction archive keys")
            target = arrays[("noisy_train" if split == "train" else "clean_heldout") + "_target"]
            predictions = finite(packed["predictions"], "predictions", target.shape)
            mass = finite(packed["mass"], "mass", (protocol[split + "_trajectories"], protocol[split + "_steps"] + 1, 3))
        rmse = float(np.sqrt(np.mean((predictions - target) ** 2)))
        close(result[split]["rmse"], rmse, "replayed RMSE")
        close(result[split]["mass_error"], float(np.max(np.abs(mass - 1.))), "replayed mass error")
        if split == "train":
            close(candidate["train_loss"], .5 * rmse ** 2 / protocol["loss_scale"] ** 2, "fit and replay training loss")
    ceiling = max(protocol["holdout_rmse_floor"], noise * protocol["holdout_rmse_noise_multiplier"])
    close(result["rmse_ceiling"], ceiling, "RMSE ceiling")
    passed = result["heldout"]["rmse"] <= ceiling and result["heldout"]["mass_error"] <= protocol["mass_tolerance"]
    require(result["endpoint_pass"] == passed, "endpoint quality gate")
    return candidate


def inspect_run(path):
    receipt, recorded = load_json(path / "receipt.json"), load_json(path / "summary.json")
    require(np.isfinite(recorded["process_wall_seconds"]) and recorded["process_wall_seconds"] >= 0,
            "process wall time")
    protocol = receipt["protocol"]
    require(protocol["schema"] == "hcsn.derivative-pair.optimizer-attribution.v1" and tuple(protocol["arms"]) == MODES, "protocol identity")
    require(receipt["mode"] in ("development", "qualification"), "run mode")
    source = receipt["source_commit"]
    require(len(source) == 40 and set(source) <= set("0123456789abcdef"), "source commit identity")
    snapshots, identities = path / "source_snapshot", receipt["source_manifest"]
    require(len(identities) == len({item["path"] for item in identities}), "duplicate source entry")
    require({item["path"] for item in identities} == {file.relative_to(snapshots).as_posix() for file in snapshots.rglob("*") if file.is_file()}, "source inventory")
    for item in identities:
        payload = (snapshots / item["path"]).read_bytes()
        require(len(payload) == item["bytes"] and hashlib.sha256(payload).hexdigest() == item["sha256"], "source snapshot identity")
    protocol_paths = [item["path"] for item in identities if item["path"].endswith("qvi_dynamic_derivative_pair_v1/PROTOCOL.json")]
    require(len(protocol_paths) == 1 and load_json(snapshots / protocol_paths[0]) == protocol, "receipt protocol changed")
    seeds, cases = protocol[receipt["mode"] + "_seeds"], []
    expected_directories = {f"seed{seed}_level{level}" for seed in seeds for level in range(len(protocol["noise_standard_deviations"]))}
    require({file.name for file in path.glob("seed*") if file.is_dir()} == expected_directories, "case coverage")
    for seed in seeds:
        previous = None
        for level, noise in enumerate(protocol["noise_standard_deviations"]):
            directory = path / f"seed{seed}_level{level}"
            case = load_json(directory / "result.json")
            require(case["seed"] == seed and case["noise_std"] == noise and set(case["methods"]) == set(MODES), "case identity")
            order = list(MODES) if (seed + level) % 2 == 0 else list(reversed(MODES))
            require(case["arm_order"] == order, "arm-order rotation")
            arrays = None
            if "generation_failure" not in case:
                arrays = check_observations(directory, protocol, noise, previous)
                previous = arrays
            common = case["common_seconds_per_arm"]
            require(np.isfinite(common) and common >= 0, "common time")
            candidates = {mode: check_method(directory, mode, case["methods"][mode], arrays, protocol, noise, common) for mode in MODES}
            if all(candidate is not None and candidate["gradient_qa"]["status"] == "passed" for candidate in candidates.values()):
                first, second = (candidates[mode]["gradient_qa"] for mode in MODES)
                require(np.array_equal(first["finite_difference"], second["finite_difference"]), "arms did not use identical FD probes")
                case["qa_gradient_mode_difference"] = float(np.max(np.abs(np.asarray(first["analytic"]) - second["analytic"])))
            for mode, candidate in candidates.items():
                if candidate is not None:
                    case["methods"][mode]["qa"] = candidate["gradient_qa"]
                    case["methods"][mode]["attempt_evaluations"] = [attempt.get("nfev") for attempt in candidate["attempts"]]
            cases.append(case)
    require(len(recorded["rows"]) == len(protocol["noise_standard_deviations"]), "summary rows")
    rows = []
    for index, noise in enumerate(protocol["noise_standard_deviations"]):
        selected = [case for case in cases if case["noise_std"] == noise]
        sums = {mode: sum(case["methods"][mode]["inclusive_seconds"] for case in selected) for mode in MODES}
        passes = {mode: sum(case["methods"][mode]["endpoint_pass"] for case in selected) for mode in MODES}
        qualified = all(passes[mode] == len(seeds) for mode in MODES)
        ratio = sums["reverse"] / sums["forward"] if qualified else None
        original = recorded["rows"][index]
        require(original["noise_std"] == noise and original["complete"] and original["cases"] == len(seeds) and original["endpoint_passes"] == passes, "summary coverage or gate")
        for mode in MODES:
            close(original["inclusive_seconds"][mode], sums[mode], "summary timing")
        if ratio is None:
            require(original["matched_quality_reverse_over_forward"] is None, "unqualified ratio")
        else:
            close(original["matched_quality_reverse_over_forward"], ratio, "summary ratio")
        rows.append(dict(original, cases_detail=selected))
    return {"name": path.name, "mode": receipt["mode"], "source_commit": receipt["source_commit"],
            "process_wall_seconds": recorded["process_wall_seconds"], "rows": rows}


def collect(runs, output):
    require(len({path.name for path in runs}) == len(runs), "duplicate archive run names")
    require(all(not output.resolve().is_relative_to(path.resolve()) for path in runs), "output inside raw run")
    analyses = [inspect_run(path) for path in runs]
    output.mkdir(parents=True, exist_ok=False)
    manifest = []
    archive = output / "RAW_DERIVATIVE_PAIR_20261221.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as packed:
        for run in runs:
            for path in sorted(run.rglob("*")):
                require(not path.is_symlink(), "raw evidence contains symlink")
                if not path.is_file():
                    continue
                payload = path.read_bytes()
                name = run.name + "/" + path.relative_to(run).as_posix()
                entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                entry.external_attr = 0o100644 << 16
                packed.writestr(entry, payload, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
                manifest.append({"path": name, "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()})
    with zipfile.ZipFile(archive) as packed:
        require(packed.testzip() is None and len(packed.namelist()) == len(manifest), "archive CRC or member count")
        for item in manifest:
            payload = packed.read(item["path"])
            require(len(payload) == item["bytes"] and hashlib.sha256(payload).hexdigest() == item["sha256"], "archive readback")
    analysis = {"runs": analyses, "checks": "Source snapshots, pairing, symmetric FD QA, all starts, selection, counters, prediction/mass arrays, costs, gates and archive bytes.",
                "limitation": "No second PDE solve or hardware reservation. Derivative mode comparisons are finite implementation measurements, not universal complexity or training claims."}
    for name, value in (("ANALYSIS.json", analysis), ("RAW_MANIFEST.json", manifest)):
        with (output / name).open("x") as stream:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
    receipt = {"archive": archive.name, "members": len(manifest), "bytes": archive.stat().st_size,
               "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(), "every_member_read_back": True}
    with (output / "ARCHIVE_READBACK_20261221.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    print(json.dumps(collect(arguments.run, arguments.output)))


if __name__ == "__main__":
    main()
