"""Validation-only selection among 58 frozen candidates for one seed.

Every static and greedy candidate actually executes its chosen paths. Sampled
actor selection uses its exact 7-path by 10-token joint law, not rollout noise.
"""
import argparse
import json
from pathlib import Path
import shutil
import time

import numpy as np
from PIL import __version__ as pillow_version

import controlled_inference as runtime
import controlled_qvi as model
import controlled_validation as laws
import training_checkpoint as checkpoint
from static_training import ROUTES
from study_data import load_split, run_identity, source_identity
from train_controlled_study import ARMS, ensure_threads


def selected_index(candidates, *, static_only=False):
    admitted = [j for j, c in enumerate(candidates) if not static_only or c["kind"] == "static"]
    if not admitted:
        raise ValueError("candidate set has no admitted baseline")
    return min(admitted, key=lambda j: (-candidates[j]["validation"]["root_ce_eta4"],
                                       candidates[j]["validation"]["mean_work"], j))


def sampled_execution_check(tree, execution):
    errors = {"state": 0., "output": 0., "token_probability": 0., "actor_probability": 0.}
    quantized_difference = 0
    for i, generation in enumerate(execution["generations"]):
        path = tuple(execution["routes"][i, :generation])
        node = tree.nodes[path]
        errors["state"] = max(errors["state"], float(np.max(np.abs(
            execution["terminal_state"][i]-node.state.flat()[i]))))
        errors["output"] = max(errors["output"], float(np.max(np.abs(execution["outputs"][i]-node.outputs[i]))))
        token = model.log_softmax(node.outputs[i:i+1, :10])[1][0]
        errors["token_probability"] = max(errors["token_probability"], float(np.max(np.abs(
            execution["token_probabilities"][i]-token))))
        image = tree.observed[i].copy()
        image[model.MISSING] = model.q.sigmoid(node.outputs[i, 10:])
        quantized_difference += int(np.count_nonzero(execution["image_u8"][i] != np.rint(image*255).astype(np.uint8)))
    for record in execution["decisions"]:
        for j, i in enumerate(record["sample_indices"]):
            path = tuple(execution["routes"][i, :record["generation"]])
            errors["actor_probability"] = max(errors["actor_probability"], float(np.max(np.abs(
                record["policy"][j]-tree.nodes[path].policy[i]))))
    if max(errors.values()) > 2e-13 or quantized_difference:
        raise AssertionError("sampled execution differs from the exact-tree selected physical leaf")
    return {"errors": errors, "quantized_pixel_differences": quantized_difference,
            "qvi_tick_examples": execution["qvi_tick_examples"],
            "controller_evaluations": execution["controller_evaluations"],
            "wall_seconds": execution["wall_seconds"], "used_for_candidate_selection": False}


def evaluate_model(arm, state, mean, batch, output, seed, candidate_offset):
    output.mkdir(parents=True, exist_ok=False)
    p, n = state.parameters, len(batch["observed"])
    rng = np.random.default_rng(202612264+seed)
    token_uniforms = rng.random(n)
    policy_uniforms = rng.random((n, 2))
    candidates, execution_cost = [], {"tick_examples": 0, "controller_examples": 0, "seconds": 0.}
    def add(candidate_id, kind, metrics, data, route=None):
        filename = candidate_id+".npz"
        np.savez_compressed(output/filename, **data)
        candidate = {"candidate_id": candidate_id, "candidate_index": candidate_offset+len(candidates),
                     "model_arm": arm, "kind": kind, "validation": metrics,
                     "law_file": f"{arm}/{filename}", "law_sha256": checkpoint.sha(output/filename),
                     "png_archive": f"{arm}/{candidate_id}.png.zip",
                     "png_archive_sha256": checkpoint.sha(output/(candidate_id+".png.zip"))}
        if route is not None:
            candidate["static_route"] = list(route)
        candidates.append(candidate)
    for name, route in ROUTES.items():
        candidate_id = arm+"__"+name
        execution = runtime.infer_static(p, mean, batch["observed"], route=route, token_uniforms=token_uniforms)
        metrics, data = laws.execution_law(execution, batch["labels"], batch["targets"], batch["indices"],
                                          output/(candidate_id+".png.zip"))
        add(candidate_id, "static", metrics, data, route)
        execution_cost["tick_examples"] += execution["qvi_tick_examples"]
        execution_cost["seconds"] += execution["wall_seconds"]
    diagnostics = {"exact_tree_tick_examples": 0}
    if arm == "joint":
        started = time.perf_counter()
        tree = model.forward(p, batch["observed"], mean)
        diagnostics.update(exact_tree_tick_examples=n*96, exact_tree_seconds=time.perf_counter()-started)
        physical = laws.output_laws(tree, batch["labels"], batch["targets"], batch["indices"],
                                    output/(arm+"__sampled.png.zip"))
        weights = laws.visible_path_weights(tree, "sampled")
        metrics, data = laws.candidate_law(physical, weights, dynamic=True)
        add(arm+"__sampled", "sampled", metrics, {**physical, **data})
        sampled = runtime.infer_controlled(p, mean, batch["observed"], mode="sampled",
                                           token_uniforms=token_uniforms, policy_uniforms=policy_uniforms)
        diagnostics["sampled_execution_check"] = sampled_execution_check(tree, sampled)
        np.savez_compressed(output/"sampled_execution.npz", policy_uniforms=policy_uniforms,
                            token_uniforms=token_uniforms, outputs=sampled["outputs"], routes=sampled["routes"],
                            generations=sampled["generations"], image_u8=sampled["image_u8"],
                            charged_work=sampled["charged_work"], sampled_tokens=sampled["sampled_tokens"])
        greedy = runtime.infer_controlled(p, mean, batch["observed"], mode="greedy", token_uniforms=token_uniforms)
        metrics, data = laws.execution_law(greedy, batch["labels"], batch["targets"], batch["indices"],
                                          output/(arm+"__greedy.png.zip"))
        add(arm+"__greedy", "greedy", metrics, data)
        execution_cost["tick_examples"] += greedy["qvi_tick_examples"]
        execution_cost["controller_examples"] += greedy["controller_evaluations"]
        execution_cost["seconds"] += greedy["wall_seconds"]
    return candidates, {"static_and_greedy_execution": execution_cost, **diagnostics}


def admitted_model(entry, manifest_parent, seed):
    arm = entry["arm"]
    path = manifest_parent/entry["path"]
    state, mean, identity, _, seconds, provenance = checkpoint.load(path, run_identity(arm, seed), entry["sha256"])
    if state.step != 240:
        raise ValueError("validation only admits the final declared checkpoint")
    summaries = entry["segment_summaries"]
    if len(summaries) != 2:
        raise ValueError("both measured training segment summaries are required")
    records = []
    for segment, ref in enumerate(summaries, 1):
        summary_path = manifest_parent/ref["path"]
        if checkpoint.sha(summary_path) != ref["sha256"]:
            raise ValueError("training summary byte identity differs")
        summary = json.loads(summary_path.read_text())
        if (any(summary.get(k) != v for k, v in identity.items())
                or summary.get("status") != "completed" or summary.get("segment") != segment
                or summary.get("start_step") != 120*(segment-1) or summary.get("stop_step") != 120*segment):
            raise ValueError("training summary is not the declared segment")
        records.append(summary)
    if (records[1]["checkpoint_sha256"] != entry["sha256"]
            or records[1]["previous_checkpoint_sha256"] != records[0]["checkpoint_sha256"]
            or provenance["previous_checkpoint_sha256"] != records[0]["checkpoint_sha256"]
            or seconds != records[1]["cumulative_optimizer_seconds"]):
        raise ValueError("two-segment optimizer lineage differs")
    cost = {"optimizer_seconds": seconds,
            "segment_wall_seconds_before_summary": sum(r["wall_seconds_before_summary"] for r in records),
            "training_contexts": sum(r["segment_training_contexts"] for r in records),
            "training_qvi_tick_examples": sum(r["segment_qvi_tick_examples"] for r in records)}
    return path, state, mean, cost


def main():
    ensure_threads()
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoints", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--seed", type=int, choices=(17, 71), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(args.checkpoints.read_text())
    if (manifest.get("schema") != "hepta.controlled-qvi.checkpoint-set.v1" or manifest.get("seed") != args.seed
            or [entry["arm"] for entry in manifest["models"]] != list(ARMS)):
        raise ValueError("checkpoint set must contain all eight declared arms in frozen order")
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output/"models").mkdir()
    started = time.perf_counter()
    batch = load_split(args.inputs, "validation")
    candidates, models = [], {}
    for entry in manifest["models"]:
        arm = entry["arm"]
        path, state, mean, cost = admitted_model(entry, args.checkpoints.parent, args.seed)
        if not np.array_equal(mean, batch["mean"]):
            raise ValueError("model_fit normalizer mismatch during validation")
        destination = args.output/"models"/(arm+".npz")
        shutil.copyfile(path, destination)
        current, execution = evaluate_model(arm, state, mean, batch, args.output/arm, args.seed, len(candidates))
        for candidate in current:
            candidate.update(model_checkpoint_path=f"models/{arm}.npz", model_checkpoint_sha256=entry["sha256"])
        candidates.extend(current)
        models[arm] = {"model_checkpoint_sha256": entry["sha256"], "training_cost": cost,
                       "validation_execution": execution}
        print(json.dumps({"evaluated_model": arm, "candidate_count": len(current), "execution": execution}), flush=True)
    if len(candidates) != 58 or len({c["candidate_id"] for c in candidates}) != 58:
        raise AssertionError("incomplete registered candidate union")
    selected, baseline = selected_index(candidates), selected_index(candidates, static_only=True)
    summary = {"schema": "hepta.controlled-qvi.validation-selection.v1", "seed": args.seed,
               "candidates": candidates, "selected_candidate_id": candidates[selected]["candidate_id"],
               "selected_static_baseline_id": candidates[baseline]["candidate_id"],
               "validation_gain_vs_best_static": candidates[selected]["validation"]["root_ce_eta4"]-candidates[baseline]["validation"]["root_ce_eta4"],
               "models": models, "source_sha256": source_identity(),
               "numpy_version": np.__version__, "pillow_version": pillow_version,
               "training_cost_all_eight_models": {k: sum(m["training_cost"][k] for m in models.values())
                                                    for k in ("optimizer_seconds", "segment_wall_seconds_before_summary", "training_contexts", "training_qvi_tick_examples")},
               "validation_selection_wall_seconds": time.perf_counter()-started,
               "validation_rows": len(batch["indices"]), "confirmation_forward_examples": 0,
               "confirmation_metrics_computed": False, "validation_is_empirical_selection_only": True,
               "candidate_order": "joint seven static routes, sampled, greedy; then seven static-trained models each with seven static routes",
               "cost_scope": "all optimizer and measured segment/search work included; cloud lease, queue and transfer time remain separate runtime receipts",
               "checkpoints_manifest_sha256": checkpoint.sha(args.checkpoints)}
    (args.output/"selection.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("candidates", "models", "source_sha256")}), flush=True)


if __name__ == "__main__":
    main()
