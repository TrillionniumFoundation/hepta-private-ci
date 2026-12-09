"""Full-population, paired, uniform-mask summaries; no selected winner."""

import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from plan import case, identity, jobs, read_protocol, runs


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    state = hashlib.sha256()
    with path.open("rb") as handle:
        for data in iter(lambda: handle.read(1024*1024), b""):
            state.update(data)
    return state.hexdigest()


def verify_inventory(root):
    inventory = read(root/"ALL_FILES.json")["files"]
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    require(not any(p.is_symlink() for p in root.rglob("*")) and actual == set(inventory)|{"ALL_FILES.json"},
            "Missing, extra or aliased original scientific evidence")
    for name, receipt in inventory.items():
        path = root/name
        require(path.stat().st_size == receipt["bytes"] and sha(path) == receipt["sha256"], "Changed original artifact: "+name)


def verify_task(root, declared, row):
    require(read(root/"CASE.json") == declared and read(root/"TASK.json") == row, "Retained task binding differs")
    require(sha(root/"LOSS.json.gz") == row["loss_receipt_sha256"]
            and sha(root/"TARGETS.json") == row["target_receipt_sha256"], "Loss/target receipt changed")
    with gzip.open(root/"LOSS.json.gz", "rt") as handle:
        loss = json.load(handle)
    require(loss["complete_form_count"] == 8, "Original complete loss population differs")
    for metric in ("joint","marginal"):
        form = next(f for f in loss["new_forms"] if f["arm"] == metric and f["estimator"] == "target_text_rb")
        require(form["risk"]["actual_cpu_hex"] == row[metric].hex(), "Reported endpoint value differs from original loss")
    require(len(row["paths"]) == 4 and [p["particle"] for p in row["paths"]] == [0,1,2,3], "Four original particles required")
    filenames = {"image":"image.png", "audio":"audio.wav", "video":"video.apng", "text":"text.txt"}
    for particle in row["paths"]:
        directory = root/f"particle-{particle['particle']:02d}"
        require(sha(directory/"PATH.json") == particle["path_sha256"], "Original path receipt changed")
        path = read(directory/"PATH.json")
        require(path["status"] == particle["status"] == "delivered" and path["service_account"]["spent_service_credits"] == 185
                and len(path["core_transitions"]) == 3 and path["observation_sha256"] == particle["observation_sha256"],
                "Incomplete original physical path")
        require({key:sha(directory/"media"/name) for key,name in filenames.items()} == path["media_sha256"],
                "Complete delivered media bytes changed")
    if row["differentiate"]:
        gradient = read(root/"GRADIENT.json")
        require(sha(root/"GRADIENT.json") == row["gradient_receipt_sha256"]
                and sha(root/"RAW_GRADIENT.npz") == gradient["raw_file_sha256"]
                and len(gradient["parameter_order"]) == len(set(gradient["parameter_order"])) == len(gradient["blocks"]) == 55
                and gradient["parameter_order"] == [b["parameter"] for b in gradient["blocks"]]
                and all(type(b["unused"]) is bool for b in gradient["blocks"]),
                "Original complete gradient evidence differs")
        return gradient
    return None


def comparisons():
    registered = runs()
    result = []
    for cv in (r for r in registered if r["estimator"] == "target_text_rb_media_cv"):
        raw = next(r for r in registered if r["estimator"] == "parent_target_text_rb"
                   and r["learning_rate"] == cv["learning_rate"] and r["training_replicate"] == cv["training_replicate"])
        result.append({"family": "primary_cv_minus_raw", "left": cv["run_id"], "right": raw["run_id"]})
    for run in registered:
        result.append({"family": "primary_trained_minus_ancestor", "left": run["run_id"], "right": "ancestor"})
    for low in (r for r in registered if r["learning_rate"] == 0.0001):
        high = next(r for r in registered if r["learning_rate"] == 0.001 and r["estimator"] == low["estimator"]
                    and r["training_replicate"] == low["training_replicate"])
        result.append({"family": "secondary_lower_lr_minus_original_lr", "left": low["run_id"], "right": high["run_id"]})
    require(len(result) == 16, "Missing registered pair")
    return result


def summarize(population, resamples):
    # Each endpoint has the same [mask, independent case-within-mask] ordering.
    endpoint = []
    for name, values in population.items():
        endpoint.append({"endpoint": name, "mean_joint": float(values[:,:,0].mean()),
                         "mean_marginal": float(values[:,:,1].mean()),
                         "by_mask": [{"mask": m+1, "joint": float(values[m,:,0].mean()),
                                      "marginal": float(values[m,:,1].mean())} for m in range(15)]})
    differences = []
    for pair in comparisons():
        delta = population[pair["left"]]-population[pair["right"]]
        for coordinate, metric in enumerate(("joint", "marginal")):
            values = delta[:,:,coordinate]
            # The same resample index matrix is used for every pair and metric.
            sampled = values[np.arange(15)[None,:,None], resamples].mean(axis=(1,2))
            intervals = np.quantile(sampled, [0.025,0.975], method="linear")
            differences.append({**pair, "metric": metric, "mean_left_minus_right": float(values.mean()),
                                "nominal_percentile_95_interval": [float(x) for x in intervals],
                                "mask_mean_differences": [float(x) for x in values.mean(axis=1)],
                                "fixed_weights": ["1/15"]*15,
                                "descriptive_interval_without_family_adjustment": True})
    require(len(differences) == 32, "Missing metric/comparison interval")
    return endpoint, differences


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--blocks", type=Path, required=True,
                        help="JSON object mapping every job_id to its original evidence directory")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    source_files = read(root/"SOURCE_MANIFEST.json")["files"]
    require(not any(p.is_symlink() for p in root.rglob("*"))
            and {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
            == set(source_files)|{"SOURCE_MANIFEST.json"}, "Missing or extra analysis source member")
    for name, expected in source_files.items():
        require(sha(root/name) == expected, "Analysis source changed")
    registered, protocol = jobs(), read_protocol()
    registration = read(root/"REGISTRATION.json")
    require(registration["protocol_sha256"] == sha(root/"PROTOCOL.json")
            and registration["population_sha256"] == identity(registered), "Frozen complete registration changed")
    mapping = read(args.blocks)
    require(isinstance(mapping, dict) and set(mapping) <= {j["job_id"] for j in registered}, "Unknown job in evidence map")
    proposed = args.output.resolve()
    for immutable in (root, *[Path(p).resolve() for p in mapping.values()]):
        require(not proposed.is_relative_to(immutable) and not immutable.is_relative_to(proposed),
                "Analysis cannot overwrite evidence or source")
    args.output.mkdir(parents=True, exist_ok=False)
    out = args.output.resolve()
    rows, complete, failures, missing, pins = [], {}, [], [], None
    for job in registered:
        name = job["job_id"]
        if name not in mapping:
            missing.append(name)
            continue
        block = Path(mapping[name]).resolve()
        verify_inventory(block)
        plan = read(block/"PLAN.json")
        require(plan["job"] == job, "Evidence is from another registered job")
        if pins is None:
            pins = plan["source_pins"]
        require(plan["source_pins"] == pins and pins["population_sha256"] == identity(registered)
                and pins["training_source_manifest_sha256"] == sha(root/"SOURCE_MANIFEST.json")
                and pins["protocol_sha256"] == sha(root/"PROTOCOL.json")
                and pins["parent_source_manifest_sha256"] == protocol["parent_source_manifest_sha256"]
                and pins["cv_source_manifest_sha256"] == protocol["cv_source_manifest_sha256"]
                and pins["kernel_profile"] == protocol["kernel_profile"] and pins["core_profile"] == protocol["core_profile"],
                "Scientific source or population differs between jobs")
        if (block/"FAILED.json").exists():
            failed = read(block/"FAILED.json")
            failures.append({"job_id": name, "failure_sha256": sha(block/"FAILED.json"),
                             "stage": failed["stage"], "completed_case_ids": failed["completed_case_ids"],
                             "message": failed["message"]})
            continue
        result = read(block/"RESULTS.json")
        require(result["job_id"] == name and result["source_pins"] == pins, "Result binding differs")
        expected = 15 if job["role"] == "train" else 60
        require(result["complete_student_paths"] == 4*expected and result["core_transitions"] == 12*expected
                and result["media_files"] == 16*expected, "Partial block cannot enter a complete result")
        if job["role"] == "train":
            require(result["status"] == "complete_training_block" and result["actual_optimizer_updates"] == 15
                    and result["completed_updates"] == 15*(job["block"]+1)
                    and result["run"] == job["run"] and len(result["updates"]) == 15,
                    "Training endpoint is not the registered complete block")
            require(sha(block/"FINAL.pt") == result["final_checkpoint_sha256"], "Endpoint checkpoint changed")
            initial, final, restored = (read(block/name) for name in ("INITIAL.json", "FINAL.json", "RESTORED.json"))
            require(sha(block/"INITIAL.json") == result["initial_receipt_sha256"]
                    and sha(block/"FINAL.json") == result["final_receipt_sha256"]
                    and sha(block/"RESTORED.json") == result["restored_receipt_sha256"]
                    and sha(block/"INITIAL.pt") == result["initial_checkpoint_sha256"] == initial["sha256"]
                    and final["sha256"] == result["final_checkpoint_sha256"]
                    and initial["completed_updates"] == 15*job["block"]
                    and final["completed_updates"] == result["completed_updates"]
                    and restored["same_actual_state"] is True
                    and restored["completed_case_ids"] == [case("TRAIN",job["run"]["training_replicate"],i)["case_id"]
                                                          for i in range(final["completed_updates"])]
                    and restored["optimizer_step_counts"] == final["optimizer_step_counts"],
                    "Complete initial/final checkpoint or actual second-instance restore evidence differs")
            counts = initial["optimizer_step_counts"]
            require(len(counts) == 55 and all(type(v) is int and 0 <= v <= initial["completed_updates"] for v in counts.values())
                    and (job["block"] != 0 or all(v == 0 for v in counts.values())), "Invalid initial Adam step counters")
            require([r["case_id"] for r in result["updates"]] == [c["case_id"] for c in job["cases"]],
                    "Wrong update cases or ordering")
            for declared, row in zip(job["cases"],result["updates"],strict=True):
                update = block/f"update-{declared['index']:03d}"
                require(sha(update/"UPDATE.json") == row["receipt_sha256"], "Actual update receipt changed")
                receipt = read(update/"UPDATE.json")
                require(receipt["actual_optimizer_updates"] == 1 and receipt["case_id"] == declared["case_id"],
                        "A registered update was not executed")
                gradient = verify_task(update/"task",declared,receipt["task"])
                require(receipt["optimizer_step_counts_before"] == counts and set(counts) == set(gradient["parameter_order"])
                        and receipt["optimizer_step_counts_after"]
                        == {b["parameter"]:counts[b["parameter"]]+int(not b["unused"]) for b in gradient["blocks"]},
                        "An Adam update was skipped, repeated, or applied to an unused parameter")
                counts = receipt["optimizer_step_counts_after"]
            require(counts == final["optimizer_step_counts"], "Final Adam counters do not match the complete update prefix")
        else:
            require(result["status"] == "complete_confirmation_block" and result["actual_optimizer_updates"] == 0
                    and result["actual_autograd_calls"] == 0 and result["endpoint"] == job["endpoint"]
                    and len(result["cases"]) == 60,
                    "Confirmation is incomplete or performed training")
            require([r["case_id"] for r in result["cases"]] == [c["case_id"] for c in job["cases"]],
                    "Wrong confirmation cases or ordering")
            for declared, row in zip(job["cases"],result["cases"],strict=True):
                verify_task(block/f"case-{declared['index']:03d}",declared,row)
        complete[name] = (block, result)
        rows.append({"job_id": name, "result_sha256": sha(block/"RESULTS.json"),
                     "raw_inventory_sha256": sha(block/"ALL_FILES.json")})

    summary = {"schema": protocol["schema"]+".analysis", "source_pins": pins,
               "registered_training_endpoints": 8, "registered_confirmation_endpoints": 9,
               "registered_confirmation_cases": 1080, "registered_jobs": 34,
               "complete_jobs": rows, "failed_jobs": failures, "missing_jobs": missing,
               "planned_population_never_reduced_to_successful_subset": True,
               "artifact_and_loss_binding_audit_performed": True,
               "independent_rederivation_of_neural_gradients_or_codec_arrays_performed": False,
               "new_neural_executions_by_analysis": 0}
    if failures or missing:
        summary.update(status="incomplete_registered_study", primary_endpoint_comparisons_emitted=False)
    else:
        population = {}
        endpoint_pins = {}
        for endpoint in ["ancestor", *[r["run_id"] for r in runs()]]:
            values = np.full((15,8,2), np.nan)
            model_hashes = set()
            for index in (0,1):
                block, result = complete[f"CONFIRMATION/{endpoint}/{index}"]
                model_hashes.add(result["model_sha256"])
                if endpoint != "ancestor":
                    train_block, training = complete[f"TRAIN/{endpoint}/1"]
                    require(read(block/"PREDECESSOR.json")["checkpoint_sha256"] == training["final_checkpoint_sha256"],
                            "Confirmation did not load the final 30-update endpoint")
                for row in result["cases"]:
                    index = row["index"]
                    require(row["case_id"] == case("CONFIRMATION",0,index)["case_id"]
                            and row["mask"] == index%15+1 and row["role"] == "CONFIRMATION",
                            "Confirmation address changed")
                    require(math.isfinite(row["joint"]) and math.isfinite(row["marginal"]), "Nonfinite endpoint metric")
                    values[index%15,index//15] = [row["joint"],row["marginal"]]
            require(len(model_hashes) == 1 and bool(np.isfinite(values).all()), "Endpoint or complete mask population differs")
            population[endpoint], endpoint_pins[endpoint] = values, next(iter(model_hashes))
        for run in runs():
            first, first_result = complete[f"TRAIN/{run['run_id']}/0"]
            second, _ = complete[f"TRAIN/{run['run_id']}/1"]
            require(read(second/"PREDECESSOR.json")["checkpoint_sha256"] == first_result["final_checkpoint_sha256"],
                    "Training block continuation changed")
            require(read(second/"INITIAL.json")["tensor_tree_sha256"] == read(first/"FINAL.json")["tensor_tree_sha256"],
                    "Full model/Adam payload changed across the 15-to-30 update continuation")
        generator = np.random.default_rng(protocol["bootstrap_seed"])
        resamples = generator.integers(0,8,size=(2000,15,8))
        with (out/"ALL_ENDPOINTS_AND_BOOTSTRAP.npz").open("xb") as handle:
            np.savez_compressed(handle, **{f"endpoint_{i:02d}": value for i,value in enumerate(population.values())},
                                common_stratified_bootstrap_indices=resamples)
        endpoints, paired = summarize(population, resamples)
        summary.update(status="complete_registered_descriptive_study", endpoints=endpoints, comparisons=paired,
                       endpoint_model_sha256=endpoint_pins, complete_student_paths=5280, core_transitions=15840,
                       media_files=21120, optimizer_updates=240,
                       arrays_sha256=sha(out/"ALL_ENDPOINTS_AND_BOOTSTRAP.npz"),
                       statistical_scope=protocol["statistics"], role_scope=protocol["role_scope"],
                       endpoint_selection_performed=False, family_wide_improvement_claimed=False,
                       broad_training_seed_uncertainty_estimated=False)
    with (out/"RESULTS.json").open("x") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


if __name__ == "__main__":
    main()
