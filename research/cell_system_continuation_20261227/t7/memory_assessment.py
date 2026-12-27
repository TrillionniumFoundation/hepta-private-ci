"""Post-commit held-out trajectories and paired family-level descriptive analysis."""
import json
import random
import statistics
import time

from memory_math import mse_record
from t7_contract import ARMS, TASKS, append, file_identity, save, sync


def mean(values):
    return statistics.fmean(values)


def percentile(ordered, probability):
    position = probability * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def bootstrap_difference(values, indices):
    sampled = sorted(sum(values[index] for index in plan) / len(plan) for plan in indices)
    return {"paired_family_differences": values, "mean_difference": mean(values),
            "percentile_interval_95": [percentile(sampled, 0.025), percentile(sampled, 0.975)],
            "replicates": len(indices), "descriptive_development_interval": True,
            "multiple_comparison_correction": False}


def learning_record(losses):
    if len(losses) != 5:
        raise ValueError("Expected the 0,4,8,12,16-example checkpoints")
    center = mean(losses)
    slope = sum((examples - 8) * (loss - center) for examples, loss in zip((0, 4, 8, 12, 16), losses)) / 160
    return {"new_examples": [0, 4, 8, 12, 16], "held_out_mse": losses,
            "initial_mse": losses[0], "final_mse": losses[-1],
            "learning_gain": losses[0] - losses[-1], "loss_slope_per_new_example": slope,
            "normalized_trapezoid_auc": (0.5 * losses[0] + sum(losses[1:4]) + 0.5 * losses[4]) / 4}


def assess_stream(fit, evaluation, table):
    seed, arm = fit["seed"], fit["arm"]
    first_anchor, last_anchor, latest_seen = {}, {}, set()
    blocks, old_task_records, proposal_rows, revisits = [], [], [], []
    first_learning = {}
    for block in fit["blocks"]:
        task, number = block["task"], block["block"]
        stages = [block["before_reset"]] + block["current_learning_checkpoints"] + [block["hot"], block["durable"]]
        scores = {}
        for stage in stages:
            stage_scores = {}
            for query_task in TASKS:
                score = mse_record(stage["effective_q32"], evaluation[query_task])
                stage_scores[query_task] = score["mse"]
                append(table, {"seed": seed, "arm": arm, "block": number, "training_task": task,
                               "visit": block["visit"], "stage": stage["stage"], "evaluation_task": query_task,
                               "state_sha256": stage["state_sha256"], **score})
            scores[stage["stage"]] = stage_scores
        current = learning_record([scores[stage["stage"]][task] for stage in block["current_learning_checkpoints"]])
        hot, durable = scores[block["hot"]["stage"]], scores[block["durable"]["stage"]]
        if block["visit"] == 1:
            first_learning[task] = current
        else:
            revisits.append({"task": task, "first": first_learning[task], "revisit": current,
                             "initial_mse_change": current["initial_mse"] - first_learning[task]["initial_mse"],
                             "auc_change": current["normalized_trapezoid_auc"] - first_learning[task]["normalized_trapezoid_auc"],
                             "warning": "A smaller gain can reflect less initial error; inspect initial, final and AUC together"})
        for old_task in sorted(latest_seen - {task}):
            old_task_records.append({"after_block": number, "other_training_task": task, "old_task": old_task,
                                     "durable_mse": durable[old_task], "hot_mse": hot[old_task],
                                     "minus_first_completion_durable_mse": durable[old_task] - first_anchor[old_task],
                                     "minus_last_completion_durable_mse": durable[old_task] - last_anchor[old_task]})
        proposal = block["consolidation"]
        relevant_tasks = sorted(block["select_ids"])
        old = {name: mse_record(proposal["reference_q32"], evaluation[name])["mse"] for name in relevant_tasks}
        new = {name: mse_record(proposal["candidate_q32"], evaluation[name])["mse"] for name in relevant_tasks}
        proposal_rows.append({"block": number, "task": task, "accepted": proposal["accepted"],
                              "gate_accepts": proposal["gate"]["accept"],
                              "evaluation_mean_gain": mean(old.values()) - mean(new.values()),
                              "reference_evaluation_mse": old, "candidate_evaluation_mse": new,
                              "posthoc_only": True})
        blocks.append({"block": number, "task": task, "visit": block["visit"], "current_learning": current,
                       "hot_mse_by_task": hot, "durable_mse_by_task": durable,
                       "expiry_mse_change_by_task": {name: durable[name] - hot[name] for name in TASKS}})
        if task not in first_anchor:
            first_anchor[task] = durable[task]
        last_anchor[task] = durable[task]
        latest_seen.add(task)
    final = blocks[-1]
    totals = {key: sum(row[key] for row in fit["blocks"]) for key in (
        "native_calls", "gradient_updates", "gradient_example_visits", "new_train_presentations",
        "teacher_example_predictions", "selector_example_predictions")}
    totals.update({"stream_cpu_seconds": fit["cpu_seconds"], "stream_wall_seconds": fit["wall_seconds"],
                   "rejected_consolidation_cpu_seconds": sum(row["costs"]["rejected_consolidation"]["cpu_seconds"] for row in fit["blocks"]),
                   "rejected_consolidation_wall_seconds": sum(row["costs"]["rejected_consolidation"]["wall_seconds"] for row in fit["blocks"]),
                   "selector_cpu_seconds": sum(row["costs"]["gate"]["cpu_seconds"] for row in fit["blocks"]),
                   "selector_wall_seconds": sum(row["costs"]["gate"]["wall_seconds"] for row in fit["blocks"])})
    return {"seed": seed, "arm": arm, "blocks": blocks, "old_task_retention": old_task_records,
            "relearning": revisits, "proposal_diagnostics": proposal_rows,
            "final_durable_mse": mean(final["durable_mse_by_task"].values()),
            "final_hot_mse": mean(final["hot_mse_by_task"].values()),
            "first_visit_auc": mean(row["current_learning"]["normalized_trapezoid_auc"] for row in blocks if row["visit"] == 1),
            "revisit_auc": mean(row["current_learning"]["normalized_trapezoid_auc"] for row in blocks if row["visit"] == 2),
            "final_minus_first_completion": {name: final["durable_mse_by_task"][name] - first_anchor[name] for name in TASKS},
            "mean_old_task_deterioration_from_last_completion": mean(row["minus_last_completion_durable_mse"] for row in old_task_records),
            "accepted_consolidations": fit["accepted_consolidations"], "rejected_consolidations": fit["rejected_consolidations"],
            "costs": totals}


def assess(output, fits, protocol):
    cpu, wall = time.process_time(), time.perf_counter()
    # Called only after FIT_COMMIT has been fsynced; no training follows this read.
    evaluation = {}
    with (output / "EVALUATION.jsonl").open("r") as stream:
        for line in stream:
            family = json.loads(line)
            if family["seed"] in evaluation:
                raise ValueError("Repeated evaluation family")
            evaluation[family["seed"]] = family["tasks"]
    if set(evaluation) != set(protocol["replicate_seeds"]):
        raise ValueError("Evaluation family set differs")
    rows = []
    with (output / "EVALUATION_TABLE.jsonl").open("xb") as table:
        for fit in fits:
            rows.append(assess_stream(fit, evaluation[fit["seed"]], table))
        sync(table)
    save(output / "ASSESSMENT_ROWS.json", rows)
    lookup = {(row["seed"], row["arm"]): row for row in rows}
    seeds = protocol["replicate_seeds"]
    rng = random.Random(protocol["bootstrap"]["seed"])
    indices = [[rng.randrange(len(seeds)) for _ in seeds] for _ in range(protocol["bootstrap"]["replicates"])]
    with (output / "BOOTSTRAP_INDICES.bin").open("xb") as stream:
        stream.write(bytes(index for plan in indices for index in plan))
        sync(stream)
    definitions = [("primary_final_durable_guarded_minus_fixed", "final_durable_mse", "fast_slow_guarded", "fixed_replay")]
    definitions += [(f"secondary_final_durable_{left}_minus_{right}", "final_durable_mse", left, right)
                    for left, right in (("fast_slow_guarded", "fast_slow_always"), ("fast_slow_always", "fixed_replay"),
                                        ("fast_only", "fixed_replay"), ("reset_retrain", "fixed_replay"))]
    definitions += [("secondary_" + metric + "_guarded_minus_fixed", metric, "fast_slow_guarded", "fixed_replay")
                    for metric in ("final_hot_mse", "first_visit_auc", "revisit_auc", "mean_old_task_deterioration_from_last_completion")]
    comparisons = {}
    for name, metric, left, right in definitions:
        difference = [lookup[(seed, left)][metric] - lookup[(seed, right)][metric] for seed in seeds]
        comparisons[name] = {"metric": metric, "left": left, "right": right, "smaller_is_better": True,
                             **bootstrap_difference(difference, indices)}
    guarded = [proposal for row in rows if row["arm"] == "fast_slow_guarded" for proposal in row["proposal_diagnostics"]]
    result = {"schema": "hepta.cell.T7.assessment.v1", "family_count": len(seeds),
              "primary_endpoint": "Final four-task equal-weight durable held-out MSE; guarded minus fixed_replay; negative favors guarded",
              "comparisons": comparisons,
              "guard_diagnostics": {"accepted": sum(row["accepted"] for row in guarded),
                                    "rejected": sum(not row["accepted"] for row in guarded),
                                    "accepted_with_negative_evaluation_gain": sum(row["accepted"] and row["evaluation_mean_gain"] < 0 for row in guarded),
                                    "rejected_with_positive_evaluation_gain": sum(not row["accepted"] and row["evaluation_mean_gain"] > 0 for row in guarded),
                                    "point_gate_has_no_statistical_safety_claim": True},
              "arm_means": {arm: {metric: mean(row[metric] for row in rows if row["arm"] == arm)
                                   for metric in ("final_durable_mse", "final_hot_mse", "first_visit_auc", "revisit_auc",
                                                  "accepted_consolidations", "rejected_consolidations")}
                            for arm in ARMS},
              "bootstrap_plan": {**file_identity(output / "BOOTSTRAP_INDICES.bin"), "shape": [10000, 24],
                                 "encoding": "row-major uint8 indices into replicate_seeds", "seed_order": seeds},
              "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.perf_counter() - wall,
              "all_negative_outcomes_retained": True,
              "scope": "Finite shared-representation synthetic stream; descriptive development comparison; no production adoption or open-ended RSI claim"}
    save(output / "ASSESSMENT.json", result)
    return result
