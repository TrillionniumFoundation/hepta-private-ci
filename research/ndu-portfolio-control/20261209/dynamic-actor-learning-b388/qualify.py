"""Eighteen complete paths and six actor gradients; no update or selection."""

import argparse
import gzip
import json
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True

import numpy as np
import torch

from actor_experiment import experiment_class
from admission import dependencies, environment, preceding_dynamic
from common import inventory, module_from, read, require, sha, write
from components import run as pure_components
from plan import case, protocol, runs


def execute(args, root, p, pins):
    out = args.output
    experiment = model = operations = None
    stage, completed = "pure_components", []
    started, cpu = time.perf_counter(), time.process_time()
    actual_paths = actual_core = actual_actor = actual_verify = 0
    try:
        pure_components(out / "COMPONENTS.json", args.dynamic_source)
        Experiment = experiment_class(args.training_source)
        experiment = Experiment(args.source, args.cv_source, args.ancestors, args.data, p, "input_history")
        from actor_objective import build, parent_factors
        from policy_features import controlled_features
        from policy_path import complete_path
        from experiments.multimodal_output_portfolio.joint_hepta_20261029.model_v3 import ControlContext
        original_path = module_from(args.dynamic_source / "path.py", "sealed_actual_dynamic_path")
        original_objective = module_from(args.dynamic_source / "objective.py", "sealed_actual_dynamic_objective")
        operations = experiment.log_class(out)
        before_rng = experiment.random_identity()
        model, imported = experiment.fresh()
        before = experiment.validate(model)
        model_hash = experiment.digest(model.state_dict())
        write(out / "ADMISSION.json", {"source_pins": pins, "environment": environment(), "ancestor": imported,
              "model_sha256": model_hash, "original_execution_snapshot": before,
              "updated_parameter_order": [n for n, _ in experiment.parameters(model)],
              "only_actor_derivatives_requested": True, "generator_requires_grad_profile_unchanged": True})
        parity, coarse, information_controls = [], [], []
        for index in range(3):
            declared = case("QUALIFICATION", index)
            mask = declared["mask"]
            folder = out / f"mask-{mask:02d}"
            folder.mkdir()
            write(folder / "CASE.json", declared)
            arrays, provenance = experiment.table.public(mask, declared["input_seed"])
            public = {name: torch.from_numpy(value.copy()).unsqueeze(0) for name, value in arrays.items()}
            np.savez_compressed(folder / "PUBLIC.npz", **arrays)
            write(folder / "INPUT.json", provenance)
            stage = {"mask": mask, "phase": "actual_original_live_path_parity"}
            candidate = complete_path(model, public, declared["particles"][0], folder / "new-live", operations, mask,
                                      initial_credits=190, horizon=3, information_profile="live_state")
            original = original_path.complete_path(model, public, declared["particles"][0], folder / "original-live", operations,
                                                   mask, initial_credits=190, horizon=3)
            left, right = candidate[2], original[2]
            for field in ("status", "observation_sha256", "media_sha256", "service_account", "actual_actor_draws",
                          "actual_core_transitions", "actual_verification_decoder_calls", "actor_score_hex", "kernel_score_hex"):
                require(left[field] == right[field], "Qualified live path parity differs: " + field)
            for field in ("initial_state", "stopped_state", "decoder", "emission"):
                require(left[field]["tensor_tree_sha256"] == right[field]["tensor_tree_sha256"], "Live terminal packet differs")
            require(len(left["core_transitions"]) == len(right["core_transitions"]), "Live transition population changed")
            for a, b in zip(left["core_transitions"], right["core_transitions"], strict=True):
                require(a["raw"]["tensor_tree_sha256"] == b["raw"]["tensor_tree_sha256"], "Full live core packet differs")
            for decision in range(3):
                old = folder / "original-live" / f"ACTOR-{decision:02d}.pt"
                new = folder / "new-live" / f"ACTOR-{decision:02d}.pt"
                require(old.exists() == new.exists(), "Live actor decision population differs")
                if old.exists():
                    old_value = torch.load(old, map_location="cpu", weights_only=True)
                    new_value = torch.load(new, map_location="cpu", weights_only=True)
                    require(experiment.digest(old_value) == experiment.digest({key: new_value[key] for key in old_value}),
                            "Original full actor values or owned RNG changed")
            require(experiment.digest(candidate[0]) == experiment.digest(original[0]), "Actual decoded output parity differs")
            for receipt in (left, right):
                actual_paths += 1
                actual_core += receipt["actual_core_transitions"]
                actual_actor += receipt["actual_actor_draws"]
                actual_verify += receipt["actual_verification_decoder_calls"]
            parity.append({"mask": mask, "status": "passed", "candidate_path_sha256": sha(folder / "new-live/PATH.json"),
                           "original_path_sha256": sha(folder / "original-live/PATH.json"), "actual_paths": 2})
            # Structural information control: no new random path or model
            # operation. Vary all current numerical state fields while keeping
            # encoded input and exact discrete action history unchanged.
            stage = {"mask": mask, "phase": "synthetic_information_exclusion_control"}
            initial_payload = torch.load(folder / "new-live/INITIAL_STATE.pt", map_location="cpu", weights_only=True)
            initial = model.state_from_tensors(initial_payload)
            other_payload = {**initial.tensors()}
            for key in ("context", "shared", "slots", "feedback"):
                other_payload[key] = other_payload[key].detach().clone() + .25
            other_payload["core"] = [{key: (1 - value if key == "event" else value + .25).detach().clone()
                                      for key, value in row.items()} for row in initial.core]
            other = model.state_from_tensors(other_payload)
            control = ControlContext(remaining=180 * .0001, initial=190 * .0001, horizon=3)
            old_feature, _, _ = controlled_features(model, initial, initial, control, "input_history", ())
            new_feature, _, _ = controlled_features(model, initial, other, control, "input_history", ())
            old_live, _, _ = controlled_features(model, initial, initial, control, "live_state", ())
            new_live, _, _ = controlled_features(model, initial, other, control, "live_state", ())
            require(torch.equal(old_feature, new_feature) and not torch.equal(old_live, new_live),
                    "The coarse actor admitted actual numerical state or live actor ignored it")
            information_controls.append({"mask": mask, "input_history_feature_bit_equal": True,
                                         "live_feature_distinguishes_current_numerics": True,
                                         "synthetic_structural_control_is_not_a_reachable_path_claim": True,
                                         "additional_core_encoder_decoder_or_random_calls": 0})
            stage = {"mask": mask, "phase": "four_actual_input_history_paths"}
            observations, factors, means, latents, guards = [], [], [], [], []
            for particle in declared["particles"]:
                directory = folder / f"input-history-{particle['index']:02d}"
                observed, factor, receipt, mean, latent = complete_path(
                    model, public, particle, directory, operations, mask, initial_credits=190, horizon=3,
                    information_profile="input_history")
                observations.append(observed)
                factors.append(factor)
                means.append(mean)
                latents.append(latent)
                guards.append({"particle": particle["index"], "status": receipt["status"],
                               "path_sha256": sha(directory / "PATH.json"), "observation_sha256": receipt["observation_sha256"]})
                actual_paths += 1
                actual_core += receipt["actual_core_transitions"]
                actual_actor += receipt["actual_actor_draws"]
                actual_verify += receipt["actual_verification_decoder_calls"]
            operations.record("target_readback", "attempt", (mask,))
            targets, weights, sampled, target_receipt = experiment.table.full_targets(arrays, mask, declared["target_seeds"], guards)
            operations.record("target_readback", "returned", (mask,))
            write(folder / "TARGETS.json", target_receipt)
            forms, loss = experiment.forms(observations, parent_factors(factors), targets, weights, sampled)
            with gzip.open(folder / "LOSS.json.gz", "xt") as handle:
                json.dump(loss, handle, sort_keys=True, allow_nan=False)
            form = forms["joint", "target_text_rb"]
            objective, objective_receipt = build(form, factors, latents, targets, weights)
            _, qualified_cv, reference_receipt = original_objective.build_dynamic(form, factors, means, latents,
                                                                                targets, weights, [0.0] * 4, 0.0)
            parameters = [value for _, value in experiment.parameters(model)]
            gradients = []
            for label, value in (("new_actor_only", objective), ("qualified_full_CV_actor_part", qualified_cv)):
                operations.record("autograd", "attempt", (mask, label))
                derivative = torch.autograd.grad(value, parameters, allow_unused=False, retain_graph=label == "new_actor_only")
                operations.record("autograd", "returned", (mask, label))
                require(all(bool(torch.isfinite(g).all()) for g in derivative), "Nonfinite actual actor derivative")
                gradients.append(derivative)
            equal = [torch.equal(a, b) for a, b in zip(*gradients, strict=True)]
            require(all(equal), "New frozen-generator actor score differs from qualified full dynamic CV actor derivative")
            with (folder / "ACTOR_GRADIENTS.npz").open("xb") as handle:
                np.savez_compressed(handle, **{f"{label}_{i:02d}": value.detach().numpy()
                    for label, rows in zip(("actor", "reference"), gradients, strict=True) for i, value in enumerate(rows)})
            row = {"mask": mask, "case_id": declared["case_id"], "risk": form.risk, "objective": objective_receipt,
                   "actor_gradient_bit_equal_blocks": equal, "actor_gradient_file_sha256": sha(folder / "ACTOR_GRADIENTS.npz"),
                   "actual_actor_gradient_vectors": 2, "actual_paths": 4,
                   "qualified_reference_actor_coefficients": reference_receipt["actor_coefficients"],
                   "qualified_reference_baselines": reference_receipt["whole_path_leave_own_out_baselines"]}
            write(folder / "RESULTS.json", row)
            coarse.append(row)
            completed.append(mask)
            del candidate, original, forms, factors, means, latents, gradients, public, arrays
        require(actual_paths == 18 and len(parity) == len(coarse) == 3, "The registered path qualification is incomplete")
        for operation, count in {"encode": 18, "stop": 18, "delivery": 18, "decoder": 18, "emission": 18,
                                 "actor": actual_actor, "verify": actual_verify, "autograd": 6, "target_readback": 3}.items():
            require(operations.counts.get(operation + "_attempt", 0)
                    == operations.counts.get(operation + "_returned", 0) == count, "Qualification operation differs: " + operation)
        require(sum(operations.counts.get(a + "_attempt", 0) for a in ("shared", "image", "audio", "video", "text"))
                == sum(operations.counts.get(a + "_returned", 0) for a in ("shared", "image", "audio", "video", "text"))
                == actual_core, "A qualification core action is missing")
        stage = "zero_update_actual_four_parameter_optimizer_checkpoint_restore"
        run = next(row for row in runs() if row["information_profile"] == "input_history")
        optimizer = experiment.optimizer(model, run["learning_rate"])
        checkpoint = experiment.checkpoint(out / "ZERO_UPDATE.pt", model, optimizer, run, 0, [], pins)
        restored, restored_optimizer, restored_ids = experiment.restore(out / "ZERO_UPDATE.pt", checkpoint["sha256"], run, 0, pins)
        require(restored_ids == [] and experiment.validate(restored) == before
                and experiment.digest(restored_optimizer.state_dict()) == experiment.digest(optimizer.state_dict())
                and set(experiment.optimizer_step_counts(restored, restored_optimizer).values()) == {0},
                "The new four-parameter optimizer/checkpoint membership does not restore at zero updates")
        write(out / "ZERO_UPDATE_RESTORE.json", {"actual_optimizer_updates": 0, "actor_parameter_blocks": 4,
              "model_sha256": experiment.digest(restored.state_dict()),
              "optimizer_sha256": experiment.digest(restored_optimizer.state_dict()),
              "optimizer_step_counts": experiment.optimizer_step_counts(restored, restored_optimizer),
              "full_model_buffers_and_optimizer_restored_in_second_instance": True})
        require(experiment.validate(model) == before and experiment.digest(model.state_dict()) == model_hash
                and experiment.random_identity() == before_rng and all(p.grad is None for p in model.parameters()),
                "A read-only qualification changed model, gradient state or unowned RNG")
        require(all(pins[k] == v for k, v in dependencies(args, root).items()), "An executing source changed")
        write(out / "RESULTS.json", {"status": "complete_actor_information_qualification", "source_pins": pins,
              "complete_paths": 18, "media_files": 72, "core_transitions": actual_core,
              "actual_actor_draws": actual_actor, "actual_verify_decoders": actual_verify,
              "actual_actor_gradient_vectors": 6, "optimizer_updates": 0,
              "zero_update_actual_actor_optimizer_restore_passed": True,
              "zero_update_restore_receipt_sha256": sha(out / "ZERO_UPDATE_RESTORE.json"),
              "original_live_path_parity_pairs": 3, "input_history_four_particle_cases": 3,
              "original_live_parity": parity, "input_history_cases": coarse,
              "synthetic_information_controls": information_controls, "actual_operations": operations.counts,
              "model_unchanged_sha256": model_hash, "training_or_policy_improvement_claimed": False,
              "complete_law_unbiasedness_or_totality_proved": False,
              "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu})
        inventory(out)
    except BaseException as error:
        if model is not None:
            with (out / "FAILED_MODEL.pt").open("xb") as handle:
                torch.save({"model": model.state_dict(), "buffers": dict(model.named_buffers()),
                            "gradients": {n: p.grad for n, p in model.named_parameters()}}, handle)
        write(out / "FAILED.json", {"stage": stage, "completed_masks": completed, "source_pins": pins,
              "actual_completed_paths": actual_paths, "registered_paths": 18,
              "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
              "operations": None if operations is None else operations.counts, "automatic_retry": False})
        if not (out / "ALL_FILES.json").exists():
            inventory(out)
        raise


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "cv-source", "dynamic-source", "training-source", "ancestors", "data", "dynamic-qualification", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for key in vars(args):
        setattr(args, key, getattr(args, key).resolve())
    root, p = Path(__file__).resolve().parent, protocol()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    pins = dependencies(args, root)
    pins["preceding_dynamic_qualification"] = preceding_dynamic(args.dynamic_qualification, p)
    for immutable in (root, args.source, args.cv_source, args.dynamic_source, args.training_source, args.ancestors,
                      args.data, args.dynamic_qualification):
        require(not args.output.is_relative_to(immutable) and not immutable.is_relative_to(args.output), "Output overlaps inputs")
    args.output.mkdir(parents=True, exist_ok=False)
    write(args.output / "PLAN.json", {"source_pins": pins, "cases": [case("QUALIFICATION", i) for i in range(3)]})
    execute(args, root, p, pins)


if __name__ == "__main__":
    main()
