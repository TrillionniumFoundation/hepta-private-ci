"""Four original ancestor tasks for the bounded native actor-gradient interface.

This runner has no provider or optimizer implementation. Scientific execution
requires a sealed new protocol, exact original inputs and the observed Kaggle
environment. The owner retains all bytes, including every rejected root and
every failed prefix; pure-file collection lives in the companion contract.
"""

import argparse
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

import dynamic_actor_qualification_contract_v1 as c


def _load_packet(path, reference, q, torch):
    c.require(c.sha(path) == reference["file_sha256"] and Path(path).stat().st_size == reference["bytes"],
              "Original tensor packet changed")
    value = torch.load(path, map_location="cpu", weights_only=True)
    c.require(q.tensor_digest(value) == reference["payload_sha256"], "Tensor payload identity changed")
    return value


def _inspect_estimate(directory, packet, declared_plan, model, q, actor, torch):
    """Only read actual outputs and do score algebra; never regenerate a path."""
    from dynamic_own_excluded_cycle_v1 import own_excluded_cycle_gradient

    directory = Path(directory)
    result = c.read_pinned(directory / "RESULT.json", packet["result_sha256"])
    c.require(result == packet["receipt"] and result["model"] == actor.model_identity(model), "Returned receipt differs")
    returned = _load_packet(directory / "LOG_H_ASCENT_GRADIENT.pt", result["gradient_packet"], q, torch)
    c.require(tuple(returned) == actor.ACTOR_PARAMETERS and tuple(packet["gradient"]) == actor.ACTOR_PARAMETERS
              and all(torch.equal(returned[n], packet["gradient"][n]) for n in returned), "Returned gradient differs")
    audits, postprocess_rows, actual = [], [], {key: 0 for key in c.root_counts(1)}
    accepted_score = None
    for record in result["roots"]:
        index = record["attempt"]
        root = directory / f"ROOT-{index:02d}"
        pair = c.read_pinned(root / "PAIR/RESULT.json", record["pair_result_sha256"])
        plan = declared_plan[index]
        c.require(pair["plan"] == plan["generation_streams"] and pair["horizon"] == c.HORIZON
                  and pair["model"] == result["model"] and pair["counts"] == c.root_counts(1)
                  and pair["canonical_X"] == record["canonical_X"], "Original complete-pair binding differs")
        score = _load_packet(root / "PAIR/ROOT_SCORE.pt", pair["score_packet"], q, torch)
        coin = _load_packet(root / "ACCEPTANCE_COIN.pt", record["coin_packet"], q, torch)
        value = pair["canonical_X"]
        numerator, denominator = value.as_integer_ratio()
        c.require(.5 <= value <= 1 and coin["probability"] == value and coin["seed"] == plan["acceptance_seed"]
                  and (coin["numerator"], coin["denominator"]) == (numerator, denominator)
                  and denominator == 2**coin["uniform_bits"]
                  and type(coin["integer_draw"]) is int and 0 <= coin["integer_draw"] < denominator
                  and record["accepted"] == (coin["integer_draw"] < numerator), "Stored exact binary64 coin differs")
        reconstructed = {name: torch.zeros_like(parameter) for name, parameter in model.named_parameters()
                         if name in actor.ACTOR_PARAMETERS}
        action_histogram = {name: 0 for name in q.ACTIONS[:5]}
        layers, hit_coordinates, survivor_coordinates = 0, 0, 0
        particle_scores = []
        for path_index, path in enumerate(pair["paths"]):
            local_score = {name: torch.zeros_like(value) for name, value in reconstructed.items()}
            path_root = root / "PAIR" / f"PARTICLE-{path_index:02d}"
            c.require(path["stream"] == plan["generation_streams"]["paths"][path_index]
                      and len(path["transitions"]) == c.HORIZON
                      and path["private_target_used_in_path"] is False, "Changed path or private target interface")
            generation = _load_packet(path_root / "GENERATION.pt", path["generation"], q, torch)
            c.require(generation["whole_H_log_mass"] is None, "No-grad native H score cannot be replaced by zero")
            for step, transition in enumerate(path["transitions"]):
                policy = torch.load(path_root / f"STEP-{step:02d}-POLICY.pt", map_location="cpu", weights_only=True)
                p, hidden, selected = policy["probabilities"][0], policy["hidden"][0], transition["action_index"]
                c.require(transition["step"] == step and transition["action"] == q.ACTIONS[selected]
                          and transition["action"] in action_histogram and not hidden.requires_grad
                          and bool(torch.isfinite(p).all()) and bool((p[:5] > 0).all())
                          and bool((p[5:] == 0).all()) and tuple(policy["legal"].shape) == (1, 7)
                          and policy["legal"].tolist() == [[True] * 5 + [False, False]], "Wrong real policy support")
                c.require(float(policy["log_probabilities"][0, selected]) == transition["log_probability"]
                          and float(generation["actor_selected_log_probabilities"][step]) == transition["log_probability"],
                          "Recorded selected policy score differs")
                local = -p.clone(); local[selected] += 1
                reconstructed["actor.2.weight"] += local[:, None] * hidden[None, :]
                reconstructed["actor.2.bias"] += local
                local_score["actor.2.weight"] += local[:, None] * hidden[None, :]
                local_score["actor.2.bias"] += local
                action_histogram[transition["action"]] += 1
                trace = _load_packet(path_root / f"STEP-{step:02d}-TRACE.pt", transition["trace"], q, torch)
                for layer in trace:
                    c.require(layer["training_gradient_representation_available"] is False
                              and layer["observed_global_hit_log_mass"] is None,
                              "Actor-only inference accidentally used a training-kernel gradient")
                    active = layer["active"]
                    hits = layer["hit"].bool() & active
                    layers += 1; hit_coordinates += int(hits.sum())
                    survivor_coordinates += int((active & ~hits).sum())
            particle_scores.append(local_score)
        tolerance = 128 * c.HORIZON * torch.finfo(torch.float64).eps
        c.require(tuple(score["joint_actor_score"]) == actor.ACTOR_PARAMETERS
                  and tuple(score["analytic_last_layer_score"]) == actor.ACTOR_PARAMETERS,
                  "Last-layer-only gradient membership changed")
        errors = []
        for name in actor.ACTOR_PARAMETERS:
            gradient = score["joint_actor_score"][name]
            c.require(gradient.dtype == torch.float64 and gradient.device.type == "cpu"
                      and not gradient.requires_grad and bool(torch.isfinite(gradient).all())
                      and torch.allclose(gradient, reconstructed[name], rtol=0, atol=tolerance)
                      and torch.allclose(score["analytic_last_layer_score"][name], reconstructed[name], rtol=0, atol=tolerance)
                      and torch.equal(score["raw_q_gradient"][name], value * gradient), "Actual full actor score algebra failed")
            errors.append(float((gradient - reconstructed[name]).abs().max()))
        if record["accepted"]:
            accepted_score = score["joint_actor_score"]
        proper = score["proper_score"]
        c.require(proper["target_expectations"].shape == (2,)
                  and proper["offdiagonal_pair_expectations"].shape == (2, 2)
                  and float(proper["offdiagonal_pair_expectations"][0, 1])
                      == float(proper["offdiagonal_pair_expectations"][1, 0]), "Canonical pair terms differ")
        postprocess_rows.append({"attempt": index, "accepted": record["accepted"], "X": value,
            "score": score["joint_actor_score"], "particle_scores": particle_scores,
            "target_kernel_expectations": [float(v) for v in proper["target_expectations"]],
            "pair_kernel_expectation": float(proper["offdiagonal_pair_expectations"][0, 1]),
            "pair_result_sha256": record["pair_result_sha256"]})
        for key, number in pair["counts"].items():
            actual[key] += number
        audits.append({"attempt": index, "root_index": plan["root_index"], "canonical_X": value,
            "accepted": record["accepted"], "pair_result_sha256": record["pair_result_sha256"],
            "coin_file_sha256": record["coin_packet"]["file_sha256"], "analytic_max_absolute_error": max(errors),
            "analytic_absolute_tolerance": tolerance, "action_histogram": action_histogram,
            "inference_layer_records": layers, "hit_coordinates": hit_coordinates,
            "survivor_coordinates": survivor_coordinates, "native_H_score_is_None": True})
    c.require(actual == result["actual_counts"] == c.root_counts(len(audits)), "Rejected work was omitted from cost")
    if accepted_score is None:
        c.require(len(audits) == c.MAX_ROOTS and result["declared_cap_zero_gradient"] is True
                  and result["accepted_attempt"] is None and all(bool((v == 0).all()) for v in returned.values()),
                  "An incomplete or failed estimate was relabeled as a declared cap")
    else:
        c.require(result["accepted_attempt"] == len(audits) - 1 and result["declared_cap_zero_gradient"] is False
                  and all(torch.equal(returned[n], -accepted_score[n]) for n in returned),
                  "Accepted gradient is not the negative complete two-path score")
    postprocess_inputs = q.save_packet(directory / "RECORDED_POSTPROCESS_INPUTS.pt", postprocess_rows)
    derived = own_excluded_cycle_gradient(postprocess_rows, max_roots=c.MAX_ROOTS,
        horizon=c.HORIZON, hidden_width=model.actor[2].in_features)
    original = derived["centered_cycle_result"]["original_success_gradient"]
    c.require(all(torch.equal(original[name], returned[name]) for name in returned),
              "The postprocessor changed the original native root-success gradient")
    postprocess_packet = q.save_packet(directory / "SAME_ROOT_GRADIENTS.pt", derived)
    centered = derived["centered_cycle_result"]
    def norm(value):
        return math.sqrt(math.fsum(float(g.square().sum()) for g in value.values()))
    postprocess = {"inputs_packet": postprocess_inputs, "gradients_packet": postprocess_packet,
        "original_success_gradient_matches_native_wrapper": True,
        "three_same_root_gradients_correlated": True, "independent_samples_or_variance_estimates_added": False,
        "new_model_calls": derived["new_model_calls"], "new_generator_particles": derived["new_generator_particles"],
        "original_success_L2": norm(original), "centered_cycle_L2": norm(centered["gradient"]),
        "own_excluded_cycle_L2": norm(derived["gradient"]),
        "centered_identity_max_errors": centered["coordinate_identity_max_errors"],
        "centered_identity_max_tolerances": centered["coordinate_identity_max_tolerances"],
        "own_excluded_identity_max_errors": derived["coordinate_identity_max_errors"],
        "own_excluded_identity_max_tolerances": derived["coordinate_identity_max_tolerances"],
        "cap_zero_convention_applies_only_to_original_success_estimator": True,
        "universal_variance_reduction_or_training_benefit_claimed": False}
    return {"recorded_gradient_matches_return": True, "recorded_analytic_score_passed": True,
        "completed_root_queries": len(audits), "actual_counts": actual, "roots": audits,
        "accepted_attempt": result["accepted_attempt"], "declared_cap_zero_gradient": accepted_score is None,
        "gradient_L2": result["gradient_L2"], "additional_native_calls": 0,
        "postprocess": postprocess,
        "coin_checked_by_stored_integer_threshold_without_redrawing": True}


def _qualify(args, root, protocol, q, actor, wrapper, torch):
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor

    entry = next(row for row in protocol["ancestor_inputs"] if row["label"] == args.ancestor)
    model, imported = load_sampled_ancestor(args.ancestor_root, entry)
    c.write_json(root / "ANCESTOR_IMPORT_ORIGINAL.json", imported)
    actor.configure_last_layer_actor(model)
    before = actor.model_identity(model)
    model_packet = q.save_packet(root / "MODEL_BEFORE.pt", {"state_dict": model.state_dict(),
        "all_named_buffers": dict(model.named_buffers()), "config": model.config,
        "requires_grad": {name: p.requires_grad for name, p in model.named_parameters()},
        "module_training": {name: m.training for name, m in model.named_modules()}, "identity": before})
    c.write_json(root / "ACTOR_INITIALIZATION.json", {"original_import_receipt_sha256": c.sha(root / "ANCESTOR_IMPORT_ORIGINAL.json"),
        "original_loader_heads_used_for_branch_actions_false_is_prior_scope": True,
        "this_study_uses_new_seed_zero_initialized_actor": True, "actor_head_loaded_from_old_checkpoint": False,
        "generator_transferred_from_exact_ancestor": True, "first_actor_layer_and_generator_frozen": True,
        "trainable_scope_for_gradient_only": list(actor.ACTOR_PARAMETERS), "optimizer_updates": 0, "model_packet": model_packet})
    law = q.data_law("QUALIFICATION", c.CASES)
    ambient_before = torch.is_grad_enabled()
    estimates = []
    for declared in c.ESTIMATES:
        index = declared["index"]
        plan = wrapper.root_plan(c.STUDY_SEEDS[args.ancestor], index, c.MAX_ROOTS)
        c.require(plan == c.declared_plan(args.ancestor, index), "Native-owned streams differ from predeclared stdlib plan")
        c.write_json(root / f"ESTIMATE-{index:02d}-STARTED.json", {**declared, "plan": plan,
            "horizon": c.HORIZON, "max_roots": c.MAX_ROOTS, "independent_estimate_not_same_seed_replay": True})
        with torch.set_grad_enabled(declared["ambient_grad_enabled"]):
            packet = wrapper.estimate_actor_log_h(model, law, source_manifest=args.base_source_manifest,
                study_seed=c.STUDY_SEEDS[args.ancestor], estimate_index=index, max_roots=c.MAX_ROOTS,
                horizon=c.HORIZON, output=root / f"ESTIMATE-{index:02d}")
            c.require(torch.is_grad_enabled() == declared["ambient_grad_enabled"], "Estimator leaked ambient grad-mode change")
        c.require(torch.is_grad_enabled() == ambient_before, "Outer ambient grad mode was not restored")
        with torch.no_grad():
            audit = _inspect_estimate(root / f"ESTIMATE-{index:02d}", packet, plan, model, q, actor, torch)
        estimates.append({**declared, "estimate_index": index, **audit, "ambient_grad_mode_restored": True,
            "result_sha256": packet["result_sha256"]})
        c.write_json(root / f"ESTIMATE-{index:02d}-AUDIT.json", estimates[-1])
    after = actor.model_identity(model)
    c.require(before == after and all(p.grad is None for p in model.parameters()), "Read-only model/gradient scope changed")
    roots = sum(row["completed_root_queries"] for row in estimates)
    result = {"schema": c.PROFILE + ".recorded-interface-qualification", "status": "qualified_recorded_interfaces",
        "ancestor": args.ancestor, "model_before": before, "model_after": after, "model_packet": model_packet,
        "estimates": estimates, "completed_root_queries": roots, "counts": c.root_counts(roots),
        "new_actor_initialized_by_original_loader_seed": 0, "old_trained_actor_behavior_claimed": False,
        "target_is_used_only_after_both_paths_for_offline_pair_score": True,
        "target_causal_intervention_or_same_seed_no_grad_parity_experiment_claimed": False,
        "complete_full_text_RB_canonical_payoff_reused": True, "all_rejected_root_costs_and_bytes_included": True,
        "inference_mode_support_claimed": False, "additional_native_calls": 0,
        "three_same_root_gradients_are_not_three_independent_observations": True,
        "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False,
        "finite_PRNG_independence_binary64_unbiasedness_or_training_benefit_claimed": False}
    pin = c.write_json(root / "QUALIFICATION.json", result)
    return {"qualification_sha256": pin, "counts": c.root_counts(roots), "completed_root_queries": roots,
        "model_unchanged": True, "ancestor_file_sha256": entry["file_sha256"], "ancestor_model_sha256": entry["model_sha256"]}


def main():
    started, cpu = time.perf_counter(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("protocol", "protocol-sha256", "source-manifest", "execution-plan", "execution-plan-sha256",
                 "base-archive", "base-source-manifest", "ancestor-root", "execution-key", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--ancestor", choices=c.ANCESTORS, required=True)
    args = parser.parse_args()
    root = Path(args.output).resolve()
    c.require(root != Path("/tmp") and root.is_relative_to(Path("/tmp")), "Raw output must be a new task-owned /tmp tree")
    for immutable in (Path(args.source_manifest).resolve().parent, Path(args.base_source_manifest).resolve().parent,
                      Path(args.ancestor_root).resolve(), Path(args.protocol).resolve().parent):
        c.require(not root.is_relative_to(immutable), "Output cannot alter immutable inputs")
    created = False
    claim = {"schema": c.PROFILE + ".claim", "ancestor": args.ancestor, "protocol_sha256": args.protocol_sha256,
        "execution_key": args.execution_key, "optimizer_updates": 0, "automatic_scientific_retry": False}
    try:
        root.mkdir(parents=True, exist_ok=False); created = True
        c.fsync_directory(root.parent); c.fsync_directory(root)
        c.write_json(root / "CLAIM.json", claim)
        protocol = c.read_protocol(args.protocol, args.protocol_sha256)
        c.verify_source(args.source_manifest, protocol)
        c.require(Path(__file__).resolve().parent == Path(args.source_manifest).resolve().parent
                  and c.sha(__file__) == protocol["source_files"][Path(__file__).name], "Runner outside sealed snapshot")
        c.verify_inputs(Path(args.protocol).resolve().parent / "inputs", protocol)
        plan = c.read_pinned(args.execution_plan, args.execution_plan_sha256)
        c.require(plan == {"schema": c.PROFILE + ".execution-plan", "protocol_sha256": args.protocol_sha256,
            "source_manifest_sha256": protocol["source_manifest_sha256"], "tasks": c.task_rows(args.protocol_sha256)},
            "Original logical plan changed")
        task = next(row for row in plan["tasks"] if row["ancestor"] == args.ancestor)
        c.require(task["execution_key"] == args.execution_key, "Undeclared/replacement execution key")
        c.require(c.sha(args.base_archive) == c.BASE_ARCHIVE and Path(args.base_archive).stat().st_size == 279759
                  and c.sha(args.base_source_manifest) == c.BASE_SOURCE, "Original base archive/source changed")
        for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ[name] = "1"
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(Path(args.base_source_manifest).resolve().parent))
        import torch
        torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.use_deterministic_algorithms(True)
        import paired_global_objective_v1 as q
        import dynamic_pair_actor_root_v1 as actor
        import dynamic_pair_root_success_v1 as wrapper
        c.require(all(Path(module.__file__).resolve().parent == Path(args.source_manifest).resolve().parent
                      for module in (q, actor, wrapper)), "Imported candidate modules are outside the sealed source")
        q.verify_source(args.base_source_manifest, c.BASE_SOURCE)
        environment = q.runtime_identity()
        c.require(environment == protocol["runtime"]["environment"] and q.digest(environment) == c.ENVIRONMENT,
                  "This original task does not match the observed 18-field runtime")
        global_rng = torch.get_rng_state().clone()
        c.write_json(root / "ENVIRONMENT.json", {"environment": environment, "environment_sha256": c.ENVIRONMENT})
        scientific = _qualify(args, root, protocol, q, actor, wrapper, torch)
        c.require(torch.equal(global_rng, torch.get_rng_state()) and q.runtime_identity() == environment,
                  "Original task changed global Torch RNG or runtime")
        c.verify_source(args.source_manifest, protocol); q.verify_source(args.base_source_manifest, c.BASE_SOURCE)
        receipt = {"schema": c.PROFILE + ".task", "status": "complete", **task, **scientific,
            "protocol_sha256": args.protocol_sha256, "source_manifest_sha256": protocol["source_manifest_sha256"],
            "execution_plan_sha256": args.execution_plan_sha256, "base_source_sha256": c.BASE_SOURCE,
            "environment": environment, "environment_sha256": c.ENVIRONMENT,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
            "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "owned_streams_consumed_and_retained": True, "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False,
            "scientific_gate_requires_all_four_new_tasks": True, "overall_execution_qualification": False,
            "cpu_seconds": time.process_time() - cpu, "wall_seconds_before_seal": time.perf_counter() - started}
        pin = c.seal_task(root, receipt)
        print(json.dumps({"status": "complete", "task_sha256": pin, "counts": receipt["counts"]}, sort_keys=True))
    except BaseException as error:
        if created:
            c.write_json(root / "FAILED.json", {**claim, "status": "failed", "exception": type(error).__name__,
                "message": str(error), "traceback": traceback.format_exc(), "all_existing_prefix_bytes_must_be_retained": True,
                "failure_is_not_a_declared_cap": True, "partial_population_admissible": False,
                "TRAIN_DEV_TEST_opened": False, "cpu_seconds": time.process_time() - cpu,
                "wall_seconds": time.perf_counter() - started})
        raise


if __name__ == "__main__":
    main()
