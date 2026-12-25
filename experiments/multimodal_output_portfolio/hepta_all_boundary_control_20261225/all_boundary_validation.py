"""Exact PNG/token laws, common-cost diagnostics and declared candidate order."""
import time
import numpy as np

import all_boundary_core as core
import all_boundary_inference as runtime
from all_boundary_static import ROUTES
from base_dependencies import adam, model, q, validation as laws


def quality_metrics(metrics, arrays):
    """Remove the actual pathwise fee before CE, not the expected fee after CE."""
    probability, reward = arrays["atom_probability"], arrays["atom_reward"]
    if reward.ndim == 3:
        gross = reward+core.PRICE*arrays["work_per_path"][None, :, None]
        axes = (1, 2)
    elif reward.ndim == 2:
        gross = reward+core.PRICE*arrays["charged_work"][:, None]
        axes = (1,)
    else:
        raise ValueError("unknown exact law layout")
    moment = np.sum(probability*np.exp(-core.ETA*gross), axis=axes)
    if not np.isfinite(moment).all() or np.any(moment <= 0):
        raise FloatingPointError("invalid gross-quality terminal moment")
    root = float(-np.log(moment.mean())/core.ETA)
    return {**metrics, "root_quality_ce_eta4": root,
            "root_ce_eta4_common_work4": root-core.PRICE*4,
            "mean_quality_reward": float(np.sum(probability*gross, axis=axes).mean()),
            "common_cost_diagnostic_does_not_replace_actual_fee_selection": True}


def selected_index(candidates, *, panels=None, static_only=False):
    valid = [i for i, c in enumerate(candidates) if (panels is None or c["panel"] in panels)
             and (not static_only or c["kind"] == "static")]
    if not valid:
        raise ValueError("empty registered candidate set")
    return min(valid, key=lambda i: (-candidates[i]["validation"]["root_ce_eta4"],
                                   candidates[i]["validation"]["mean_work"],
                                   candidates[i]["candidate_index"]))


def sampled_execution_check(tree, execution):
    if tree.profile != core.PROFILE or execution.get("profile") != core.PROFILE:
        raise ValueError("all8 parity cannot reinterpret a legacy readout")
    errors = {"state": 0., "outputs": 0., "token_probability": 0., "actor_probability": 0.}
    quantized_changes = 0
    for i, generation in enumerate(execution["generations"]):
        path = tuple(execution["routes"][i, :generation])
        node = tree.nodes[path]
        errors["state"] = max(errors["state"], float(np.max(np.abs(execution["terminal_state"][i]-node.state.flat()[i]))))
        errors["outputs"] = max(errors["outputs"], float(np.max(np.abs(execution["outputs"][i]-node.outputs[i]))))
        token = model.log_softmax(node.outputs[i:i+1, :10])[1][0]
        errors["token_probability"] = max(errors["token_probability"], float(np.max(np.abs(
            execution["token_probabilities"][i]-token))))
        image = tree.observed[i].copy()
        image[core.MISSING] = q.sigmoid(node.outputs[i, 10:])
        quantized_changes += int(np.count_nonzero(execution["image_u8"][i] != np.rint(image*255).astype(np.uint8)))
    for record in execution["decisions"]:
        for j, i in enumerate(record["sample_indices"]):
            path = tuple(execution["routes"][i, :record["generation"]])
            errors["actor_probability"] = max(errors["actor_probability"], float(np.max(np.abs(
                record["policy"][j]-tree.nodes[path].policy[i]))))
    if max(errors.values()) > 2e-13 or quantized_changes:
        raise AssertionError("lazy all8 execution differs from its exact-tree physical leaf")
    return {"errors": errors, "quantized_pixel_differences": quantized_changes,
            "qvi_tick_examples": execution["qvi_tick_examples"],
            "controller_evaluations": execution["controller_evaluations"],
            "wall_seconds": execution["wall_seconds"], "used_for_candidate_selection": False}


def evaluate_model(panel, arm, state, mean, batch, output, seed, candidate_offset, *, baseline_only=False):
    output.mkdir(parents=True, exist_ok=False)
    p, n, identifier = state.parameters, len(batch["observed"]), panel+"__"+arm
    rng = np.random.default_rng(202612274+seed)
    token_uniforms, policy_uniforms = rng.random(n), rng.random((n, 2))
    candidates = []
    execution_cost = {"tick_examples": 0, "controller_examples": 0, "seconds": 0.}
    def add(suffix, kind, metrics, arrays, route=None):
        candidate_id = identifier+"__"+suffix
        filename = candidate_id+".npz"
        np.savez_compressed(output/filename, **arrays)
        candidate = {"candidate_id": candidate_id, "candidate_index": candidate_offset+len(candidates),
                     "panel": panel, "model_arm": arm, "kind": kind,
                     "validation": quality_metrics(metrics, arrays),
                     "law_file": f"{identifier}/{filename}", "law_sha256": adam.sha(output/filename),
                     "png_archive": f"{identifier}/{candidate_id}.png.zip",
                     "png_archive_sha256": adam.sha(output/(candidate_id+".png.zip"))}
        if route is not None:
            candidate["static_route"] = list(route)
        candidates.append(candidate)
    routes = {"static_Emit": ()} if baseline_only else ROUTES
    for name, route in routes.items():
        execution = runtime.infer_static(p, mean, batch["observed"], route=route, token_uniforms=token_uniforms)
        metrics, arrays = laws.execution_law(execution, batch["labels"], batch["targets"], batch["indices"],
                                            output/(identifier+"__"+name+".png.zip"))
        add(name, "static", metrics, arrays, route)
        execution_cost["tick_examples"] += execution["qvi_tick_examples"]
        execution_cost["seconds"] += execution["wall_seconds"]
    diagnostics = {"exact_tree_tick_examples": 0}
    if arm == "joint" and not baseline_only:
        started = time.perf_counter()
        tree = core.forward(p, batch["observed"], mean)
        diagnostics.update(exact_tree_tick_examples=n*96, exact_tree_seconds=time.perf_counter()-started)
        physical = laws.output_laws(tree, batch["labels"], batch["targets"], batch["indices"],
                                    output/(identifier+"__sampled.png.zip"))
        weights = laws.visible_path_weights(tree, "sampled")
        metrics, arrays = laws.candidate_law(physical, weights, dynamic=True)
        add("sampled", "sampled", metrics, {**physical, **arrays})
        sampled = runtime.infer_controlled(p, mean, batch["observed"], mode="sampled",
                                           token_uniforms=token_uniforms, policy_uniforms=policy_uniforms)
        diagnostics["sampled_execution_check"] = sampled_execution_check(tree, sampled)
        np.savez_compressed(output/"sampled_execution.npz", policy_uniforms=policy_uniforms,
                            token_uniforms=token_uniforms, outputs=sampled["outputs"], routes=sampled["routes"],
                            generations=sampled["generations"], image_u8=sampled["image_u8"],
                            charged_work=sampled["charged_work"], sampled_tokens=sampled["sampled_tokens"])
        greedy = runtime.infer_controlled(p, mean, batch["observed"], mode="greedy", token_uniforms=token_uniforms)
        metrics, arrays = laws.execution_law(greedy, batch["labels"], batch["targets"], batch["indices"],
                                            output/(identifier+"__greedy.png.zip"))
        add("greedy", "greedy", metrics, arrays)
        execution_cost["tick_examples"] += greedy["qvi_tick_examples"]
        execution_cost["controller_examples"] += greedy["controller_evaluations"]
        execution_cost["seconds"] += greedy["wall_seconds"]
    return candidates, {"static_and_greedy_execution": execution_cost, **diagnostics}
