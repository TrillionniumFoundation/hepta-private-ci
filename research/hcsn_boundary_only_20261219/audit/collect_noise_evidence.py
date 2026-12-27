"""Verify saved noisy-event runs and retain complete, deterministic raw evidence."""

import argparse
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np


def require(condition, message):
    if not condition:
        raise ValueError(message)


def close(actual, expected, name):
    require(np.isfinite(actual) and np.isclose(actual, expected, rtol=2e-12, atol=1e-25), name)


def load_json(path):
    return json.loads(path.read_text())


def check_observations(directory, protocol, noise_std, previous):
    with np.load(directory / "observations.npz", allow_pickle=False) as packed:
        arrays = {name: packed[name] for name in packed.files}
    expected_keys = {split + "_" + name for split in ("clean_train", "heldout")
                     for name in ("u", "x0", "b0", "target")}
    expected_keys.update(("normalized_noise", "noisy_train_target"))
    require(set(arrays) == expected_keys, "unexpected observation keys")
    require(all(np.isfinite(values).all() for values in arrays.values()), "nonfinite observations")
    for split, count, steps in (("clean_train", protocol["train_trajectories"], protocol["train_steps"]),
                                 ("heldout", protocol["heldout_trajectories"], protocol["heldout_steps"])):
        require(arrays[split + "_u"].shape == (count, steps, 3), "input shape")
        require(arrays[split + "_target"].shape == (count, steps, 2), "event shape")
        require(arrays[split + "_b0"].shape == (count, 3), "boundary shape")
        state = arrays[split + "_x0"]
        require(state.ndim == 2 and state.shape[0] == count, "state shape")
    shape = arrays["clean_train_target"].shape
    require(arrays["normalized_noise"].shape == shape and arrays["noisy_train_target"].shape == shape,
            "noise shape")
    expected = arrays["clean_train_target"] + noise_std * arrays["normalized_noise"]
    require(np.array_equal(arrays["noisy_train_target"], expected), "noise realization changed")
    if previous is not None:
        for name in expected_keys - {"noisy_train_target"}:
            require(np.array_equal(arrays[name], previous[name]), "unpaired cross-level observations: " + name)
    return arrays


def check_method(directory, method, result, arrays, protocol, noise_std):
    require(result["inclusive_seconds"] >= result["exclusive_seconds"] >= 0, "negative timing")
    if result["status"] != "candidate":
        require(not result["endpoint_pass"], "rejected method marked passed")
        require(not (directory / (method + "_predictions.npz")).exists(), "rejection has predictions")
        return
    candidate = load_json(directory / (method + "_before_heldout.json"))
    parameters = np.asarray(result["parameters"])
    require(parameters.shape == (5,) and np.isfinite(parameters).all(), "invalid candidate")
    require(np.array_equal(parameters, candidate["parameters"]), "candidate changed after selection")
    bounds = np.asarray(protocol["bounds"])
    require(np.all(parameters >= bounds[:, 0]) and np.all(parameters <= bounds[:, 1]), "candidate outside bounds")
    with np.load(directory / (method + "_predictions.npz"), allow_pickle=False) as packed:
        require(packed.files == ["predictions"], "unexpected prediction keys")
        predictions = packed["predictions"]
    require(predictions.shape == arrays["heldout_target"].shape and np.isfinite(predictions).all(), "prediction shape")
    rmse = float(np.sqrt(np.mean((predictions - arrays["heldout_target"]) ** 2)))
    close(result["rmse"], rmse, "heldout RMSE disagrees with raw predictions")
    error = float(np.max(np.abs(parameters - protocol["teacher_parameters"])))
    close(result["parameter_max_error"], error, "parameter error disagrees")
    threshold = max(protocol["holdout_rmse_floor"], protocol["holdout_rmse_noise_multiplier"] * noise_std)
    require(np.isfinite(result["mass_error"]) and result["mass_error"] >= 0, "invalid recorded mass error")
    passed = rmse <= threshold and result["mass_error"] <= protocol["mass_tolerance"]
    require(result["endpoint_pass"] == passed, "quality gate disagrees")


def inspect_run(path):
    receipt = load_json(path / "receipt.json")
    protocol = receipt["protocol"]
    require(receipt["mode"] in ("development", "qualification"), "unknown run mode")
    seeds = protocol[receipt["mode"] + "_seeds"]
    source = receipt["source_commit"]
    require(len(source) == 40 and set(source) <= set("0123456789abcdef"), "invalid source commit")
    cases = []
    for seed in seeds:
        previous = None
        for level, noise_std in enumerate(protocol["noise_standard_deviations"]):
            directory = path / f"seed{seed}_level{level}"
            case = load_json(directory / "result.json")
            require(case["seed"] == seed and case["noise_std"] == noise_std, "case identity differs")
            require(set(case["methods"]) == set(protocol["methods"]), "method missing or added")
            if case.get("status") == "generation_failed":
                require(all(not result["endpoint_pass"] for result in case["methods"].values()), "failed generation passed")
            else:
                arrays = check_observations(directory, protocol, noise_std, previous)
                previous = arrays
                require(set(case["learner_keys"]) == {"u", "x0", "b0", "target"}, "learner input contract")
                for method, result in case["methods"].items():
                    check_method(directory, method, result, arrays, protocol, noise_std)
                    close(result["inclusive_seconds"], result["exclusive_seconds"] + case["common_seconds_per_arm"],
                          "inclusive clock does not contain full common cost")
            cases.append(case)
    original = load_json(path / "summary.json")
    require(len(original["rows"]) == len(protocol["methods"]) * len(protocol["noise_standard_deviations"]), "summary size")
    rows = []
    for noise_std in protocol["noise_standard_deviations"]:
        selected = [case for case in cases if case["noise_std"] == noise_std]
        bp_seconds = sum(case["methods"]["bp"]["inclusive_seconds"] for case in selected)
        bp_passed = all(case["methods"]["bp"]["endpoint_pass"] for case in selected)
        for method in protocol["methods"]:
            results = [case["methods"][method] for case in selected]
            inclusive = [result["inclusive_seconds"] for result in results]
            passed = sum(result["endpoint_pass"] for result in results)
            ratio = bp_seconds / sum(inclusive) if method != "bp" and bp_passed and passed == len(seeds) else None
            matched = [row for row in original["rows"] if row["noise_std"] == noise_std and row["method"] == method]
            require(len(matched) == 1, "duplicate or absent summary row")
            recorded = matched[0]
            require(recorded["cases"] == len(seeds) and recorded["endpoint_passes"] == passed, "summary gate count")
            require(recorded["rmse"] == [result.get("rmse") for result in results], "summary RMSE values")
            require(recorded["parameter_max_error"] == [result.get("parameter_max_error") for result in results],
                    "summary parameter errors")
            close(recorded["inclusive_seconds"], sum(inclusive), "summary timing sum")
            if ratio is None:
                require(recorded["matched_quality_time_ratio"] is None, "inadmissible speed ratio")
            else:
                close(recorded["matched_quality_time_ratio"], ratio, "speed ratio differs")
            rows.append({"noise_std": noise_std, "method": method, "seeds": seeds,
                         "endpoint_passes": passed, "cases": len(seeds),
                         "rejections": sum(result["status"] != "candidate" for result in results),
                         "rmse": [result.get("rmse") for result in results],
                         "parameter_max_error": [result.get("parameter_max_error") for result in results],
                         "mass_error": [result.get("mass_error") for result in results],
                         "inclusive_seconds": inclusive, "sum_seconds": sum(inclusive),
                         "matched_quality_time_ratio": ratio})
    return {"name": path.name, "mode": receipt["mode"], "source_commit": source,
            "protocol_schema": protocol["schema"], "process_wall_seconds": original["wall_seconds"], "rows": rows}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect(runs, output):
    require(len({path.name for path in runs}) == len(runs), "run basenames must be unique")
    analysis = {"schema": "hcsn.noisy-event.evidence.v1", "collector_sha256": digest(Path(__file__)),
                "verification_scope": "Recomputed RMSE, parameter error and fixed gates from saved arrays; checked paired noise, timing arithmetic, pre-heldout candidates and complete cases. Mass error is the recorded full replay diagnostic, not a second independent simulation. Timings are local one-shot workflows, not a complexity or lifecycle-cost claim.",
                "runs": [inspect_run(path) for path in runs]}
    output.mkdir(parents=True, exist_ok=False)
    entries = []
    archive = output / "RAW_NOISE_RUNS_20261221.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as packed:
        for run in runs:
            for path in sorted(run.rglob("*")):
                require(not path.is_symlink(), "symlink in raw evidence")
                if not path.is_file():
                    continue
                name = run.name + "/" + path.relative_to(run).as_posix()
                content = path.read_bytes()
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                packed.writestr(info, content, compresslevel=9)
                entries.append({"path": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()})
    failed_development = any(run["mode"] == "development" and any(row["endpoint_passes"] < row["cases"]
                             for row in run["rows"]) for run in analysis["runs"])
    analysis["archive"] = {"file": archive.name, "bytes": archive.stat().st_size, "sha256": digest(archive),
                           "file_count": len(entries), "includes_failed_development": failed_development}
    for name, value in (("ANALYSIS.json", analysis), ("RAW_MANIFEST.json", {"files": entries})):
        with (output / name).open("x") as stream:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
    return analysis


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="append", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    report = collect(arguments.run, arguments.output)
    print(json.dumps({"archive": report["archive"], "runs": [run["name"] for run in report["runs"]]}))


if __name__ == "__main__":
    main()
