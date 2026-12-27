"""Full paired finite laws and original target-blind token/pixel execution."""

import time

import numpy as np

import canonical_generator as canonical
from experiment_io import ACTUAL_STRATEGIES
from experiment_io import SEEDS
from experiment_io import STRATEGIES
from experiment_io import bootstrap_contrasts
from experiment_io import specifications
from experiment_io import summary_metrics
from experiment_io import write_json
from qualification import realized_quality


def execute_actual(model, weights, inputs, ids, seed, dataset_code, actual_specs):
    """This execution function receives no ground-truth label or clean target."""
    n = len(inputs)
    shape = (len(actual_specs), n)
    outputs = {"token": np.empty(shape, np.int8), "image": np.empty(shape + (64,), np.float32),
               "route": np.empty(shape, np.int8), "macs": np.empty(shape, np.int32),
               "forced_stop": np.empty(shape, bool), "trace_length": np.empty(shape, np.int8),
               "trace_token": np.full(shape + (2,), -1, np.int8),
               "trace_action": np.full(shape + (2,), -1, np.int8),
               "trace_spent_before": np.zeros(shape + (2,), np.int32),
               "trace_controller_macs": np.zeros(shape + (2,), np.int16),
               "trace_scores": np.zeros(shape + (2, 2), np.float64),
               "trace_score_count": np.zeros(shape + (2,), np.int8)}
    for strategy, (_, spec) in enumerate(actual_specs):
        for row, (x, original_id) in enumerate(zip(inputs, ids)):
            rng = np.random.default_rng(np.random.SeedSequence([2026122603, dataset_code, seed, int(original_id)]))
            result = model.rollout(weights, x, spec.get("policy", {}), rng, static_route=spec.get("route"))
            index = (strategy, row)
            for name in ("token", "image", "macs", "forced_stop"):
                outputs[name][index] = result[name]
            outputs["route"][index] = canonical.ROUTES.index(result["route"])
            outputs["trace_length"][index] = len(result["trace"])
            for step, trace in enumerate(result["trace"]):
                trace_index = index + (step,)
                for name in ("token", "spent_before", "controller_macs"):
                    outputs["trace_" + name][trace_index] = trace[name]
                outputs["trace_action"][trace_index] = ("STOP", "T", "I").index(trace["action"])
                if trace["scores"] is not None:
                    count = len(trace["scores"])
                    outputs["trace_score_count"][trace_index] = count
                    outputs["trace_scores"][trace_index][:count] = trace["scores"]
    if outputs["macs"].max() > 18000 or not np.isfinite(outputs["image"]).all():
        raise AssertionError("Actual execution exceeded budget or produced nonfinite pixels")
    return outputs


def score_actual(outputs, targets, labels):
    """Ground truth enters only after every actual output in this batch exists."""
    quality = np.empty(outputs["token"].shape, np.float64)
    for strategy, row in np.ndindex(quality.shape):
        quality[strategy, row] = realized_quality(
            {"token": outputs["token"][strategy, row], "image": outputs["image"][strategy, row]},
            targets[row], labels[row])
    return {"quality": quality, "utility": quality - canonical.FEE * outputs["macs"]}


def evaluate_dataset(model, weights_by_seed, selections, data, dataset_name, dataset_code, output):
    started = time.monotonic()
    all_moments, report = [], {}
    executed_count, executed_macs, maximum_macs = 0, 0, 0
    for seed in SEEDS:
        seed_started = time.monotonic()
        weights, selection = weights_by_seed[seed], selections[str(seed)]
        exact_specs, actual_specs = specifications(selection)
        exact_chunks = {name: [] for name, _ in exact_specs}
        actual_chunks = []
        for first in range(0, len(data["id"]), 64):
            last = min(first + 64, len(data["id"]))
            tree = canonical.build_tree(model, weights, data["x"][first:last])
            rewards = model.quality(tree, data["target"][first:last], data["label"][first:last])
            for name, spec in exact_specs:
                exact_chunks[name].append(canonical.score(tree, rewards, **spec))
            actual = execute_actual(model, weights, data["x"][first:last], data["id"][first:last],
                                    seed, dataset_code, actual_specs)
            actual.update(score_actual(actual, data["target"][first:last], data["label"][first:last]))
            actual_chunks.append(actual)
        exact = {name: {key: np.concatenate([chunk[key] for chunk in chunks]) for key in chunks[0]}
                 for name, chunks in exact_chunks.items()}
        actual = {key: np.concatenate([chunk[key] for chunk in actual_chunks], axis=1) for key in actual_chunks[0]}
        stacked = {key: np.stack([exact[name][key] for name in STRATEGIES]) for key in exact[STRATEGIES[0]]}
        np.savez_compressed(output / (dataset_name + "_seed" + str(seed) + "_law.npz"),
                            id=data["id"], **stacked)
        np.savez_compressed(output / (dataset_name + "_seed" + str(seed) + "_actual.npz"),
                            id=data["id"], **actual)
        all_moments.append(stacked["moment"])
        count, macs = int(actual["token"].size), int(actual["macs"].sum())
        executed_count += count
        executed_macs += macs
        maximum_macs = max(maximum_macs, int(actual["macs"].max()))
        report[str(seed)] = {"exact": {name: summary_metrics(exact[name]) for name in STRATEGIES},
                             "actual": {name: {"mean_quality": float(actual["quality"][i].mean()),
                                                "mean_utility": float(actual["utility"][i].mean()),
                                                "mean_macs": float(actual["macs"][i].mean())}
                                        for i, name in enumerate(ACTUAL_STRATEGIES)},
                             "actual_rollout_count": count, "actual_rollout_model_macs": macs,
                             "wall_seconds": time.monotonic() - seed_started}
        print(dataset_name, seed, "rows", len(data["id"]), "actual_rollouts", count, flush=True)
        write_json(output / (dataset_name + "_progress.json"), report)
    moments = np.stack(all_moments)
    contrasts, bootstrap = bootstrap_contrasts(moments, selections, dataset_code)
    np.savez_compressed(output / (dataset_name + "_bootstrap.npz"), paired_row_contrasts=bootstrap)
    result = {"population": dataset_name, "rows": len(data["id"]), "historical_reanalysis": True,
              "seeds": report, "contrasts": contrasts,
              "actual_rollouts": executed_count, "actual_rollout_model_macs": executed_macs,
              "maximum_actual_path_macs": maximum_macs, "wall_seconds": time.monotonic() - started,
              "uncertainty_scope": "Descriptive image-row resampling on historical data; no fresh holdout, writer-cluster or retraining uncertainty"}
    write_json(output / (dataset_name + "_summary.json"), result)
    return result
