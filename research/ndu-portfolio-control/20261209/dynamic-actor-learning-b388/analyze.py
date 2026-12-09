"""All 108 shards and all seven endpoints; paired descriptive comparisons only."""

import argparse
from pathlib import Path

import numpy as np

from admission import verify_barrier
from common import read, require, sha, verify_source, write
from evidence import block
from plan import case, endpoints, identity, jobs, population, protocol, runs


METRICS = ("joint", "marginal", "mean_service_credits", "mean_path_cpu_seconds", "mean_path_wall_seconds")


def comparisons():
    result = []
    for rep in protocol()["training_replicates"]:
        result.append({"family": "primary_live_minus_input_history", "left": f"live_state-seed{rep}",
                       "right": f"input_history-seed{rep}"})
    for run in runs():
        result.append({"family": "trained_minus_own_ancestor_policy", "left": run["run_id"],
                       "right": "ancestor-" + run["information_profile"]})
    for endpoint in endpoints():
        if endpoint["endpoint"] != "FIT-selected-fixed-word":
            result.append({"family": "policy_minus_FIT_selected_complete_word_family", "left": endpoint["endpoint"],
                           "right": "FIT-selected-fixed-word"})
    require(len(result) == 12, "The registered comparison population changed")
    return result


def summarize(values, resamples):
    endpoint_rows, comparisons_rows = [], []
    for name, array in values.items():
        endpoint_rows.append({"endpoint": name, "uniform_mask_means": dict(zip(METRICS, map(float, array.mean(axis=(0, 1))), strict=True)),
                              "by_mask": [{"mask": index + 1, **dict(zip(METRICS, map(float, array[index].mean(axis=0)), strict=True))}
                                          for index in range(15)]})
    for pair in comparisons():
        difference = values[pair["left"]] - values[pair["right"]]
        for coordinate, metric in enumerate(METRICS):
            data = difference[:, :, coordinate]
            sampled = data[np.arange(15)[None, :, None], resamples].mean(axis=(1, 2))
            interval = np.quantile(sampled, [.025, .975], method="linear")
            comparisons_rows.append({**pair, "metric": metric, "mean_left_minus_right": float(data.mean()),
                                     "nominal_percentile_95_interval": [float(x) for x in interval],
                                     "mask_mean_differences": [float(x) for x in data.mean(axis=1)],
                                     "fixed_mask_weights": ["1/15"] * 15,
                                     "descriptive_not_familywise_confirmatory": True,
                                     "physical_time_scheduler_dependence_not_removed_by_pairing": metric.endswith("seconds")})
    require(len(comparisons_rows) == 60, "All 12 comparisons times five metrics must be reported")
    return endpoint_rows, comparisons_rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--blocks", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, p = Path(__file__).resolve().parent, protocol()
    own = verify_source(root, "SOURCE_MANIFEST.json")
    registration = read(root / "REGISTRATION.json")
    require(registration["protocol_sha256"] == sha(root / "PROTOCOL.json")
            and registration["population_sha256"] == identity(population()), "The original registration changed")
    mapping = read(args.blocks)
    registered = jobs()
    require(set(mapping) <= {j["job_id"] for j in registered}, "An unknown job entered the evidence map")
    for immutable in (root, args.freeze.resolve(), *[Path(value).resolve() for value in mapping.values()]):
        require(not args.output.resolve().is_relative_to(immutable) and not immutable.is_relative_to(args.output.resolve()),
                "Analysis must not alter original sources or evidence")
    args.output.mkdir(parents=True, exist_ok=False)
    complete, failed, missing, pins, ancestors = {}, [], [], None, set()
    actual = {"complete_student_paths": 0, "media_files": 0, "core_transitions": 0, "stochastic_actor_draws": 0,
              "verification_decoder_calls": 0, "actual_service_credits": 0, "actual_optimizer_updates": 0,
              "actual_autograd_calls": 0, "cpu_seconds": 0.0, "wall_seconds": 0.0}
    for job in registered:
        name = job["job_id"]
        if name not in mapping:
            missing.append(name)
            continue
        directory = Path(mapping[name])
        if (directory / "FAILED.json").exists() or not (directory / "RESULTS.json").exists():
            failed.append({"job_id": name, "failed_receipt_sha256": sha(directory / "FAILED.json")
                           if (directory / "FAILED.json").exists() else None})
            continue
        result, tasks, inventory_hash = block(directory, job, pins)
        if pins is None:
            pins = result["source_pins"]
            require(pins["source_manifest_sha256"] == own and pins["population_sha256"] == identity(population()),
                    "Actual source/population differs")
        ancestors.add(result["ancestor_frozen_generator_sha256"])
        for key in actual:
            actual[key] += result[key]
        complete[name] = {"root": directory, "result": result, "tasks": tasks, "inventory_sha256": inventory_hash}
    summary = {"schema": p["schema"] + ".complete-population-analysis", "registered_shards": 108,
               "registered_fixed_words": 247, "registered_actor_endpoints": 4, "registered_confirmation_models": 7,
               "registered_main_paths": 34920, "registered_main_media_files": 139680,
               "registered_optimizer_updates": 480, "missing_jobs": missing, "failed_jobs": failed,
               "complete_jobs": [{"job_id": name, "result_sha256": sha(row["root"] / "RESULTS.json"),
                                  "inventory_sha256": row["inventory_sha256"]} for name, row in complete.items()],
               "source_pins": pins, "actual_complete_shard_totals": actual,
               "complete_population_never_reduced_to_successful_subset": True,
               "artifact_loss_and_cost_binding_audit_performed": True,
               "independent_neural_gradient_or_media_array_rederivation_performed": False,
               "new_neural_executions_by_analysis": 0}
    if failed or missing:
        summary.update(status="incomplete_registered_study", endpoint_comparisons_emitted=False)
        write(args.output / "RESULTS.json", summary)
        return
    require(len(complete) == 108 and len(ancestors) == 1 and actual["complete_student_paths"] == 34920
            and actual["media_files"] == 139680 and actual["actual_optimizer_updates"] == 480
            and actual["actual_autograd_calls"] == 480, "The actual complete study denominator differs")
    frozen, selection = verify_barrier(args.freeze, pins)
    require(frozen["ancestor_frozen_generator_sha256"] == next(iter(ancestors)), "The frozen generator changed")
    for name, receipt in frozen["all_preconfirmation_shards"].items():
        require(sha(complete[name]["root"] / "RESULTS.json") == receipt["result_sha256"]
                and complete[name]["inventory_sha256"] == receipt["inventory_sha256"],
                "A preconfirmation shard changed after the global freeze")
    for job in registered:
        if job["role"] == "TRAIN" and job["previous"] is not None:
            current, previous = complete[job["job_id"]]["root"], complete[job["previous"]]["root"]
            require(read(current / "INITIAL.json")["tensor_tree_sha256"] == read(previous / "FINAL.json")["tensor_tree_sha256"],
                    "The full model/Adam chain changed")
    values, endpoint_hashes = {}, {}
    for endpoint in endpoints():
        name = endpoint["endpoint"]
        array = np.full((15, 8, len(METRICS)), np.nan, dtype=np.float64)
        hashes = set()
        for index in (0, 1):
            row = complete[f"CONFIRMATION/{name}/{index}"]
            directory, result = row["root"], row["result"]
            barrier = read(directory / "CONFIRMATION_BARRIER.json")
            require(barrier["freeze_sha256"] == sha(args.freeze / "FROZEN.json")
                    and barrier["selection_sha256"] == sha(args.freeze / "FIT_SELECTION.json"),
                    "A confirmation shard used a different global freeze or fixed selection")
            hashes.add(result["model_sha256"])
            if endpoint["run"] is not None:
                expected = next(x for x in frozen["trained_endpoints"] if x["run_id"] == name)
                require(result["model_sha256"] == expected["model_sha256"]
                        and read(directory / "PREDECESSOR.json")["checkpoint_sha256"] == expected["final_checkpoint_sha256"],
                        "Confirmation did not use the original frozen 120-update endpoint")
            else:
                require(result["model_sha256"] == p["ancestor_full_imported_state_sha256"], "An ancestor baseline changed")
            for task_row in row["tasks"]:
                address = task_row["index"]
                require(task_row["case_id"] == case("CONFIRMATION", address)["case_id"]
                        and task_row["mask"] == address % 15 + 1, "A paired confirmation address changed")
                array[address % 15, address // 15] = [task_row[m] for m in METRICS]
                if name == "FIT-selected-fixed-word":
                    require(task_row["fixed_actions"] == selection["selected_actions"], "Fixed selection changed during confirmation")
        require(len(hashes) == 1 and bool(np.isfinite(array).all()), "A frozen model or complete paired case is missing")
        values[name], endpoint_hashes[name] = array, next(iter(hashes))
    random = np.random.default_rng(p["bootstrap_seed"])
    resamples = random.integers(0, 8, size=(p["bootstrap_replicates"], 15, 8))
    with (args.output / "ALL_ENDPOINTS_AND_BOOTSTRAP.npz").open("xb") as handle:
        np.savez_compressed(handle, **{f"endpoint_{i:02d}": value for i, value in enumerate(values.values())},
                            common_stratified_bootstrap_indices=resamples)
    endpoints_rows, paired = summarize(values, resamples)
    summary.update(status="complete_registered_descriptive_study", endpoints=endpoints_rows, comparisons=paired,
                   endpoint_model_sha256=endpoint_hashes, frozen_generator_sha256=next(iter(ancestors)),
                   fit_selection=selection, fit_selection_sha256=sha(args.freeze / "FIT_SELECTION.json"),
                   all_frozen_before_confirmation_sha256=sha(args.freeze / "FROZEN.json"),
                   arrays_sha256=sha(args.output / "ALL_ENDPOINTS_AND_BOOTSTRAP.npz"),
                   endpoint_selection_on_confirmation_performed=False, familywise_policy_improvement_claimed=False,
                   fixed_family_population_optimality_claimed=False, broad_training_seed_uncertainty_estimated=False,
                   role_scope=p["role_scope"], statistical_scope=p["statistics"],
                   causal_scope="Initial encoded input plus complete discrete action-history features versus the original live-state interface; differences may include useful state-computation/representation effects, not exclusively new stochastic information or a verification-only ablation.",
                   actual_shard_wall_times_are_not_parallel_study_elapsed_time=True)
    write(args.output / "RESULTS.json", summary)


if __name__ == "__main__":
    main()
