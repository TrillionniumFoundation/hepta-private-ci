"""Retain all nine endpoints and64 declared descriptive paired metric intervals."""

import argparse
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True

import numpy as np

from admission import inventory, read, require, sha, write


METRICS = ("ndu_J", "joint", "marginal", "joint_sampled_text")


def comparisons(p):
    from study_plan import runs
    result = [{"family": "trained_minus_ancestor", "left": run["run_id"], "right": "ancestor"} for run in runs(p)]
    for rep in p["training_replicates"]:
        for left, right in (("cv_ndu", "raw_ndu"), ("cv_fixed_risk", "cv_ndu"),
                            ("cv_dual_risk", "cv_ndu"), ("cv_dual_risk", "cv_fixed_risk")):
            result.append({"family": left + "_minus_" + right, "left": f"{left}-seed{rep}", "right": f"{right}-seed{rep}"})
    require(len(result) == 16, "Declared paired comparison family changed")
    return result


def training_readback(job, directory, pins, p):
    from integrity import verify_case, verify_inventory
    from risk_bridge import next_multiplier
    from train_state import dual_state
    from study_plan import prefix
    inventory_sha = verify_inventory(directory)
    result = read(directory / "RESULTS.json")
    initial, final = read(directory / "INITIAL.json"), read(directory / "FINAL.json")
    require(result["status"] == "complete_registered_NDU_training_block" and result["job_id"] == job["job_id"]
            and result["source_pins"] == pins and len(result["cases"]) == 15
            and result["actual_optimizer_updates"] == result["actual_autograd_calls"] == 15,
            "Original training block is incomplete")
    require(initial["completed_updates"] == 15*job["block"] and final["completed_updates"] == 15*(job["block"]+1)
            and result["final_checkpoint_sha256"] == final["sha256"] == sha(directory / "FINAL.pt")
            and result["initial_checkpoint_sha256"] == initial["sha256"] == sha(directory / "INITIAL.pt"),
            "Original complete training endpoints changed")
    model, optimizer, dual = initial["model_sha256"], initial["optimizer_sha256"], initial["dual_state"]
    for declared, row in zip(job["cases"], result["cases"], strict=True):
        here = directory / f"case-{declared['index']:03d}"
        require(row == read(here / "UPDATE.json") and row["case_id"] == declared["case_id"] and row["index"] == declared["index"],
                "Retained original update differs from its registered position")
        verify_case(here, declared, row)
        gradient = read(here / "RAW_COMBINED_GRADIENT.json")
        require(sha(here / "RAW_COMBINED_GRADIENT.json") == row["raw_gradient_receipt_sha256"]
                and sha(here / "RAW_COMBINED_GRADIENT.npz") == gradient["file_sha256"]
                and gradient["tensor_tree_sha256"] == row["raw_gradient_tensor_tree_sha256"]
                and len(gradient["parameter_order"]) == 55 and gradient["scalars"] == 589968,
                "A full original55-block gradient is missing or changed")
        require(row["model_before_sha256"] == model and row["optimizer_before_sha256"] == optimizer and row["dual_before"] == dual
                and len(row["optimizer_step_counts_before"]) == len(row["optimizer_step_counts_after"]) == 55
                and set(row["optimizer_step_counts_before"].values()) == {declared["index"]}
                and set(row["optimizer_step_counts_after"].values()) == {declared["index"]+1},
                "Original full model/Adam/dual update chain is discontinuous")
        expected = next_multiplier(job["run"]["arm"], dual["multiplier"], row["joint"], p)
        require(row["dual_after"] == dual_state(job["run"], declared["index"]+1, expected, p), "Dual increment differs from preupdate risk")
        model, optimizer, dual = row["model_after_sha256"], row["optimizer_after_sha256"], row["dual_after"]
    restored = read(directory / "RESTORED.json")
    require(model == final["model_sha256"] == restored["model_sha256"]
            and optimizer == final["optimizer_sha256"] == restored["optimizer_sha256"]
            and dual == final["dual_state"] == restored["dual_state"]
            and restored["completed_case_ids"] == prefix(p, job["run"], final["completed_updates"]),
            "Final actual second-instance restore differs from its complete update chain")
    return result, {"job_id": job["job_id"], "result_sha256": sha(directory / "RESULTS.json"), "inventory_sha256": inventory_sha}


def summaries(rows, p):
    from study_plan import runs
    endpoints = ["ancestor", *[run["run_id"] for run in runs(p)]]
    population = {}
    for name in endpoints:
        values = np.full((15, 8, len(METRICS)), np.nan)
        for row in rows[name]:
            values[row["mask"]-1, row["index"]//15] = [row[metric] for metric in METRICS]
        require(bool(np.isfinite(values).all()), "Incomplete registered model/mask/case metric population")
        population[name] = values
    rng = np.random.Generator(np.random.PCG64(p["bootstrap_seed"]))
    resamples = rng.integers(0, 8, size=(p["bootstrap_replicates"], 15, 8), dtype=np.int64)
    means = [{"endpoint": name,
              "means": {metric: math.fsum(values[:, :, j].flat)/120 for j, metric in enumerate(METRICS)},
              "by_mask": [{"mask": m+1, **{metric: math.fsum(values[m, :, j])/8 for j, metric in enumerate(METRICS)}} for m in range(15)]}
             for name, values in population.items()]
    differences = []
    for pair in comparisons(p):
        delta = population[pair["left"]] - population[pair["right"]]
        for j, metric in enumerate(METRICS):
            values = delta[:, :, j]
            sampled = values[np.arange(15)[None, :, None], resamples].mean(axis=(1, 2))
            ci = np.quantile(sampled, [.025, .975], method="linear")
            differences.append({**pair, "metric": metric, "mean_left_minus_right": math.fsum(values.flat)/120,
                "nominal_percentile95_interval": [float(v) for v in ci],
                "mask_mean_differences": [math.fsum(values[m])/8 for m in range(15)],
                "uniform_mask_weights": ["1/15"]*15, "descriptive_not_familywise_or_accepted_update": True})
    require(len(differences) == 64, "A registered comparison or metric was dropped")
    return population, resamples, means, differences


def main():
    parser = argparse.ArgumentParser()
    for name in ("rr-source", "freeze", "selection", "blocks", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for name, value in vars(args).items():
        setattr(args, name, value.resolve())
    sys.path.insert(0, str(args.rr_source))
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root))
    from evidence_readback import evaluation_rows, frozen_read
    from integrity import verify_inventory
    from plan import identity
    from study_plan import jobs, protocol
    from study_runner import bridge_admission
    p = protocol()
    mapping, frozen = read(args.blocks), frozen_read(args.freeze, root)
    registered = jobs(p)
    require(set(mapping) == {job["job_id"] for job in registered}, "All101 registered jobs must be retained")
    require(frozen["source_pins"]["population_sha256"] == identity(registered), "Study population differs")
    for path in (root, args.rr_source, args.freeze, args.selection, args.blocks, *map(Path, mapping.values())):
        require(not args.output.is_relative_to(path) and not path.is_relative_to(args.output), "Analysis overlaps immutable evidence")
    complete, results = [], {}
    preflight = Path(mapping["PREFLIGHT"])
    require(bridge_admission(preflight, frozen["source_pins"]) == frozen["bridge_qualification_sha256"], "Wrong bridge qualification")
    verify_inventory(preflight)
    results["PREFLIGHT"] = read(preflight / "RESULTS.json")
    complete.append({"job_id": "PREFLIGHT", "result_sha256": sha(preflight / "RESULTS.json")})
    for job in registered:
        if job["role"] == "TRAIN":
            result, receipt = training_readback(job, Path(mapping[job["job_id"]]), frozen["source_pins"], p)
            results[job["job_id"]] = result
            complete.append(receipt)
    fit_map = {key: value for key, value in mapping.items() if key.startswith("FIT/")}
    conf_map = {key: value for key, value in mapping.items() if key.startswith("CONFIRMATION/")}
    fit, fit_receipts = evaluation_rows(fit_map, "FIT", p, frozen, sha(args.freeze / "FROZEN.json"))
    selection = read(args.selection / "SELECTION.json")
    require(selection["status"] == "complete_registered_FIT_selection_before_confirmation"
            and selection["source_pins"] == frozen["source_pins"] and selection["FIT_blocks"] == fit_receipts
            and selection["freeze_sha256"] == sha(args.freeze / "FROZEN.json"), "Original complete FIT selection binding differs")
    from study_plan import runs
    order = [run["run_id"] for run in runs(p)]
    recomputed = {name: {metric: math.fsum(row[metric] for row in rows)/30 for metric in METRICS}
                  for name, rows in fit.items()}
    eligible = [name for name in order if recomputed[name]["joint"] <= p["risk_cap"]]
    chosen = min(eligible, key=lambda name: (recomputed[name]["ndu_J"], recomputed[name]["joint"], order.index(name))) if eligible else min(
        order, key=lambda name: (recomputed[name]["joint"], recomputed[name]["ndu_J"], order.index(name)))
    require(selection["all_endpoint_FIT_means"] == recomputed and selection["eligible_candidate_ids"] == eligible
            and selection["chosen_candidate"] == chosen
            and selection["chosen_model_sha256"] == frozen["endpoints"][chosen]["model_sha256"]
            and selection["candidate_accepted_or_deployed"] is False,
            "Original FIT selection differs from full-population literal recomputation")
    confirmation, conf_receipts = evaluation_rows(conf_map, "CONFIRMATION", p, frozen, sha(args.freeze / "FROZEN.json"), sha(args.selection / "SELECTION.json"))
    complete.extend([*fit_receipts, *conf_receipts])
    for key, value in {**fit_map, **conf_map}.items():
        results[key] = read(Path(value) / "RESULTS.json")
    totals = {name: sum(result["counts"][name] for result in results.values()) for name in results["PREFLIGHT"]["counts"]}
    require(len(results) == 101 and totals["candidate_roots"] == 9252 and totals["original_references"] == 12
            and totals["encode"] == 2325 and totals["autograd"] == 975 and totals["optimizer_step"] == 960,
            "Complete registered actual population counts differ")
    population, resamples, means, differences = summaries(confirmation, p)
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output / "ALL_ENDPOINTS_AND_BOOTSTRAP.npz").open("xb") as handle:
        np.savez_compressed(handle, bootstrap_indices=resamples, **{f"endpoint{i:02d}": values for i, values in enumerate(population.values())})
    write(args.output / "RESULTS.json", {"status": "complete_registered_actual_RR_NDU_training_study", "source_pins": frozen["source_pins"],
          "all101_jobs": complete, "all_endpoint_order": list(population), "metrics": list(METRICS),
          "all_nine_confirmation_means": means, "all64_nominal_paired_comparisons": differences,
          "selection_sha256": sha(args.selection / "SELECTION.json"), "FIT_chosen_candidate": selection["chosen_candidate"],
          "freeze_sha256": sha(args.freeze / "FROZEN.json"), "actual_population_counts": totals,
          "array_file_sha256": sha(args.output / "ALL_ENDPOINTS_AND_BOOTSTRAP.npz"),
          "two_training_seeds_do_not_estimate_general_retraining_uncertainty": True,
          "all_raw_artifacts_loss_primals_media_and_Adam_dual_chains_checked": True,
          "independent_neural_derivative_reexecution_or_population_gradient_certificate": False,
          "fixed_known_data_not_natural_generalization": True, "new_neural_calls_by_analysis": 0,
          "joint_NDU_risk_gate_executed_or_candidate_accepted": False})
    inventory(args.output)


if __name__ == "__main__":
    main()
