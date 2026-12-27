"""One frozen boundary-only controller-identification and Adam comparison run."""

import argparse
import gzip
import hashlib
import json
import platform
import time
import traceback
from dataclasses import asdict
from pathlib import Path

import numpy as np
import scipy

from known import Known, Counts, forward, observation, pack, replay
from direct import fit_boundaries
from bp import adam, loss_and_gradient
from qualification import gradient_check, guards_and_rank


ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[2]


def serial(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def save(path, value):
    path.write_text(json.dumps(value, default=serial, ensure_ascii=False,
                               allow_nan=False, indent=2) + "\n")


def hashes(frozen):
    return {name: hashlib.sha256((REPO / name).read_bytes()).hexdigest()
            for name in frozen["source_sha256"]}


def inputs_from_seed(seed, count, steps, channels, bound):
    sequence = np.random.SeedSequence(seed)
    return [np.random.default_rng(child).uniform(-bound, bound, (steps, channels))
            for child in sequence.spawn(count)]


def generated(known, vector, inputs, counts):
    result = forward(known, vector, inputs, counts)
    boundary = np.vstack((known.initial_boundary, result["boundary"]))
    return {"boundary": boundary, "inputs": inputs, "intensity": result["intensity"]}


def parameter_metrics(vector, true_vector):
    delta = np.asarray(vector) - true_vector
    return {"maximum_parameter_error": float(np.max(np.abs(delta))),
            "parameter_rmse": float(np.sqrt(np.mean(delta * delta)))}


def heldout(known, vector, truth, counts):
    records = []
    for case, item in enumerate(truth):
        result = forward(known, vector, item["inputs"], counts)
        bd = result["boundary"] - item["boundary"][1:]
        jd = result["intensity"] - item["intensity"]
        records.append({"case": case, "boundary_rmse": float(np.sqrt(np.mean(bd * bd))),
                        "intensity_rmse": float(np.sqrt(np.mean(jd * jd))),
                        "predicted_boundary": result["boundary"],
                        "predicted_intensity": result["intensity"]})
    return records


def summarize_prediction(records):
    return [{k: v for k, v in item.items() if not k.startswith("predicted_")}
            for item in records]


def self_recovery_control(known, old_vector, true_vector, inputs, radius):
    counts, started = Counts(), time.perf_counter()
    record = {"initial_vector": old_vector, "observed": []}
    try:
        for u in inputs:
            record["observed"].append(generated(known, old_vector, u, counts))
        fit = fit_boundaries(known, record["observed"], radius, counts)
        record.update(status=fit["status"], fit=fit)
        if fit["status"] == "identified":
            record.update(
                maximum_self_recovery_error=float(np.max(np.abs(fit["vector"] - old_vector))),
                external_teacher_distance_before=float(np.linalg.norm(old_vector - true_vector)),
                external_teacher_distance_after=float(np.linalg.norm(fit["vector"] - true_vector)))
    except Exception as error:
        record.update(status="failed", exception=f"{type(error).__name__}: {error}",
                      traceback=traceback.format_exc())
    record.update(counts=asdict(counts), seconds=time.perf_counter() - started)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    if output.exists():
        raise FileExistsError("refuse to overwrite frozen run")
    p = json.loads((ROOT / "protocol.json").read_text())
    frozen = json.loads((ROOT / "frozen_sources.json").read_text())
    before = hashes(frozen)
    if before != frozen["source_sha256"]:
        raise ValueError("frozen source identity mismatch")
    output.mkdir(parents=True)
    save(output / "protocol.json", p)
    save(output / "sources_before.json", before)
    save(output / "started.json", {"source_commit": args.source_commit,
                                 "protocol_sha256": hashlib.sha256((ROOT / "protocol.json").read_bytes()).hexdigest(),
                                 "frozen_sha256": hashlib.sha256((ROOT / "frozen_sources.json").read_bytes()).hexdigest()})
    started = time.perf_counter()
    raw = {"training_truth": [], "observed_panels": [], "holdout_truth": [],
           "direct": [], "adam": [], "self_recovery": None}
    summary = {"schema": "hcsn-controller-learning-v1", "source_commit": args.source_commit,
               "versions": {"python": platform.python_version(),
                            "numpy": np.__version__, "scipy": scipy.__version__},
               "direct": [], "adam": [], "failure": None}
    try:
        known = Known(p["known"])
        true_vector = pack(p["teacher_controller"])
        train_inputs = inputs_from_seed(p["training_seed"], p["training_runs"],
            p["training_steps"], known.inputs, p["input_bound"])
        test_inputs = inputs_from_seed(p["heldout_seed"], p["heldout_runs"],
            p["heldout_steps"], known.inputs, p["input_bound"])
        generation_counts = Counts()
        generation_started = time.perf_counter()
        for index, u in enumerate(train_inputs):
            item = generated(known, true_vector, u, generation_counts)
            raw["training_truth"].append(item)
            save(output / f"teacher_train_{index}.json", item)
        for index, u in enumerate(test_inputs):
            item = generated(known, true_vector, u, generation_counts)
            raw["holdout_truth"].append(item)
            save(output / f"teacher_holdout_{index}.json", item)
        summary["generation"] = {"counts": asdict(generation_counts),
                                  "seconds": time.perf_counter() - generation_started}
        noise_rng = np.random.default_rng(p["boundary_noise_seed"])
        standardized = [noise_rng.standard_normal((p["training_steps"], known.cells))
                        for _ in train_inputs]
        for noise in p["boundary_noise_std"]:
            observed = []
            for truth, perturbation in zip(raw["training_truth"], standardized):
                b = truth["boundary"].copy()
                b[1:] += noise * perturbation
                observed.append(observation(known, b, truth["inputs"]))
            raw["observed_panels"].append({"noise_std": noise, "observed": observed})
        initial_vectors = {str(seed): np.random.default_rng(seed).normal(
            0, p["adam"]["initial_std"], known.parameter_count) for seed in p["adam"]["seeds"]}
        first_seed = str(p["adam"]["seeds"][0])
        qualification_started = time.perf_counter()
        try:
            qualification = gradient_check(known, initial_vectors[first_seed],
                                           raw["observed_panels"][0]["observed"][0], p)
        except Exception as error:
            qualification = {"passed": False, "exception": f"{type(error).__name__}: {error}",
                             "traceback": traceback.format_exc()}
        qualification["seconds"] = time.perf_counter() - qualification_started
        save(output / "gradient_qualification.json", qualification)
        summary["gradient_qualification_passed"] = qualification["passed"]
        print(json.dumps({"stage": "teacher_and_gradient", "gradient_passed": qualification["passed"]}), flush=True)

        for panel in raw["observed_panels"]:
            noise, observed = panel["noise_std"], panel["observed"]
            count, evaluation_count = Counts(), Counts()
            fit_started = time.perf_counter()
            record = {"noise_std": noise}
            try:
                result = fit_boundaries(known, observed, p["inverse_radius"], count)
                fit_seconds = time.perf_counter() - fit_started
                record.update({k: v for k, v in result.items()
                               if k not in ("design", "target", "replay", "rows")})
                record["fit_seconds"] = fit_seconds
                record["fit_counts"] = asdict(count)
                extra = {"fit": result, "noise_std": noise}
                evaluation_started = time.perf_counter()
                if result["status"] == "identified":
                    record.update(parameter_metrics(result["vector"], true_vector))
                    replay_error = [float(np.sqrt(np.mean(
                        (r["intensity"][1:] - truth["intensity"]) ** 2)))
                        for r, truth in zip(result["replay"], raw["training_truth"])]
                    record["replayed_intensity_rmse"] = replay_error
                    training = loss_and_gradient(known, result["vector"], observed,
                        p["adam"]["loss_scale"], evaluation_count, gradient=False)
                    predicted = heldout(known, result["vector"], raw["holdout_truth"], evaluation_count)
                    record["training_loss"] = training["loss"]
                    record["training_boundary_rmse"] = training["boundary_rmse"]
                    record["heldout"] = summarize_prediction(predicted)
                    extra.update(training=training, heldout=predicted)
                if noise == 0:
                    controls = guards_and_rank(known, observed[0], result["design"],
                                               result["target"], p["inverse_radius"])
                    save(output / "guard_rank_controls.json", controls)
                    summary["guard_rank_controls"] = controls
                record["evaluation_counts"] = asdict(evaluation_count)
                record["evaluation_seconds"] = time.perf_counter() - evaluation_started
                extra["record"] = record
                raw["direct"].append(extra)
            except Exception as error:
                error_text = f"{type(error).__name__}: {error}"
                if record.get("status") == "identified":
                    record.update(evaluation_failure=error_text,
                                  evaluation_counts=asdict(evaluation_count),
                                  traceback=traceback.format_exc())
                    raw["direct"].append({"record": record, "fit": result})
                else:
                    record.update(status="failed", exception=error_text,
                                  fit_seconds=time.perf_counter() - fit_started,
                                  fit_counts=asdict(count), evaluation_counts=asdict(evaluation_count),
                                  traceback=traceback.format_exc())
                    raw["direct"].append({"record": record})
            summary["direct"].append(record)
            save(output / f"direct_noise_{noise}.json", record)
            print(json.dumps({"stage": "direct", "noise": noise, "status": record["status"]}), flush=True)

        old_vector = initial_vectors[first_seed]
        self_record = self_recovery_control(known, old_vector, true_vector,
                                           train_inputs, p["inverse_radius"])
        raw["self_recovery"] = self_record
        summary["self_recovery"] = {k: v for k, v in self_record.items()
                                   if k not in ("fit", "observed")}
        save(output / "self_recovery.json", self_record)
        print(json.dumps({"stage": "self_recovery", "status": self_record["status"]}), flush=True)

        for panel in raw["observed_panels"]:
            for seed, initial_vector in initial_vectors.items():
                count, evaluation_count = Counts(), Counts()
                if not qualification["passed"]:
                    record = {"noise_std": panel["noise_std"], "seed": int(seed),
                              "status": "not_run_unqualified_gradient"}
                    summary["adam"].append(record)
                    continue
                result = adam(known, initial_vector, panel["observed"], p["adam"], count)
                record = {"noise_std": panel["noise_std"], "seed": int(seed),
                          "status": result["status"], "fit_seconds": result["fit_seconds"],
                          "fit_counts": asdict(count), "iterations_completed": result["updates_completed"]}
                extra = {"fit": result}
                evaluation_started = time.perf_counter()
                if result["status"] == "completed":
                    record.update(parameter_metrics(result["vector"], true_vector))
                    record["training_loss"] = result["final"]["loss"]
                    record["training_boundary_rmse"] = result["final"]["boundary_rmse"]
                    try:
                        predicted = heldout(known, result["vector"], raw["holdout_truth"], evaluation_count)
                        record["heldout"] = summarize_prediction(predicted)
                        extra["heldout"] = predicted
                    except Exception as error:
                        record["heldout_failure"] = f"{type(error).__name__}: {error}"
                else:
                    record["exception"] = result["exception"]
                record["evaluation_counts"] = asdict(evaluation_count)
                record["evaluation_seconds"] = time.perf_counter() - evaluation_started
                extra["record"] = record
                raw["adam"].append(extra)
                summary["adam"].append(record)
                save(output / f"adam_noise_{panel['noise_std']}_seed_{seed}.json", extra)
                print(json.dumps({"stage": "adam", "noise": panel["noise_std"],
                                  "seed": seed, "status": result["status"],
                                  "seconds": result["fit_seconds"]}), flush=True)
    except Exception as error:
        summary["failure"] = {"exception": f"{type(error).__name__}: {error}",
                              "traceback": traceback.format_exc()}
    after = hashes(frozen)
    summary["sources_unchanged"] = after == before == frozen["source_sha256"]
    summary["total_seconds"] = time.perf_counter() - started
    raw_bytes = json.dumps(raw, default=serial, allow_nan=False, separators=(",", ":")).encode()
    compressed = gzip.compress(raw_bytes, mtime=0)
    (output / "raw_data.json.gz").write_bytes(compressed)
    summary["raw_uncompressed_sha256"] = hashlib.sha256(raw_bytes).hexdigest()
    summary["raw_compressed_sha256"] = hashlib.sha256(compressed).hexdigest()
    summary["raw_compressed_bytes"] = len(compressed)
    clean = next((r for r in summary["direct"] if r["noise_std"] == 0), {})
    summary["nominal_checks"] = {
        "clean_identified": clean.get("status") == "identified",
        "clean_parameter_error": clean.get("maximum_parameter_error", float("inf"))
                                <= p["nominal_max_parameter_error"],
        "gradient_wrapper_qualified": summary.get("gradient_qualification_passed", False),
        "source_identity_preserved": summary["sources_unchanged"],
    }
    save(output / "sources_after.json", after)
    save(output / "summary.json", summary)
    print(json.dumps({"stage": "finished", "failure": summary["failure"],
                      "nominal_checks": summary["nominal_checks"],
                      "seconds": summary["total_seconds"]}), flush=True)


if __name__ == "__main__":
    main()

