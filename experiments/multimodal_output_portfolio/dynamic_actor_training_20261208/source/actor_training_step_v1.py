"""One original actor-SGD update from two independent stopped-root estimates."""
import copy
import math
from pathlib import Path
import resource
import time
import traceback

import torch

import actor_training_contract_v1 as c
import actor_training_estimator_v1 as estimator
import dynamic_pair_actor_root_v1 as actor
import paired_global_objective_v1 as q
from actor_training_checkpoint_v1 import (
    durable_packet, frozen_identity, numerical_identity, save_checkpoint, validate_state,
)


def run_step(model, optimizer, history, *, binding, initial_identity, frozen_sha256,
             source_manifest, execution_key, predecessor, before_checkpoint, output):
    started, cpu = time.perf_counter(), time.process_time()
    root = estimator._safe_output(output, source_manifest)
    attempted, returned, committed = False, False, False
    estimates = []
    try:
        completed = len(history); step = completed+1
        c.require(1 <= step <= c.STEPS and (predecessor is None) == (step == 1), "Only the next complete update may run")
        expected = next(row for row in c.task_rows(binding["protocol_sha256"])
                        if row["mode"] == "update" and row["ancestor"] == binding["ancestor"]
                        and row["arm"] == binding["arm"] and row["step"] == step)
        c.require(execution_key == expected["execution_key"], "Different original update key")
        c.write_json(root / "CLAIM.json", {"schema": c.PROFILE + ".step-claim", "binding": binding,
            "step": step, "execution_key": execution_key, "predecessor": predecessor,
            "declared_estimates": c.ESTIMATES_PER_STEP, "declared_max_roots_per_estimate": c.MAX_ROOTS,
            "automatic_retry_or_replacement": False})
        before = validate_state(model, optimizer, history, completed, binding)
        global_rng = torch.get_rng_state().clone()
        c.require(frozen_identity(model) == frozen_sha256, "Fixed generator/first-layer/buffers changed before this step")
        if completed == 0:
            c.require(before_checkpoint is None and numerical_identity(model, optimizer) == initial_identity
                      and before["parameters_sha256"] == c.QUALIFIED_INITIAL_PARAMETER_SHA[binding["ancestor"]],
                      "Initial model/empty SGD differs from the actually qualified seed-zero ancestor")
            before_checkpoint = save_checkpoint(model, optimizer, history, binding=binding, completed=0,
                initial_identity=initial_identity, frozen_sha256=frozen_sha256, parent=None,
                path=root / "INITIAL_CHECKPOINT.pt")
        else:
            c.require(before_checkpoint["binding"] == binding and before_checkpoint["completed_updates"] == completed
                      and before_checkpoint["initial_numerical_sha256"] == initial_identity
                      and before_checkpoint["frozen_parameters_and_buffers_sha256"] == frozen_sha256
                      and before_checkpoint["numerical_state_sha256"] == numerical_identity(model, optimizer)
                      and predecessor["overall_original_task_admitted"] is True
                      and predecessor["checkpoint_file_sha256"] == before_checkpoint["file_sha256"]
                      and predecessor["checkpoint_payload_sha256"] == before_checkpoint["payload_sha256"],
                      "The complete official predecessor/checkpoint has not been admitted")
        c.write_json(root / "BEFORE_CHECKPOINT.json", before_checkpoint)
        for index in range(c.ESTIMATES_PER_STEP):
            estimates.append(estimator.estimate(model, ancestor=binding["ancestor"], step=step, estimate_index=index,
                source_manifest=source_manifest, output=root / f"ESTIMATE-{index:02d}"))
        c.require(actor.model_identity(model) == before and all(p.grad is None for p in model.parameters()),
                  "Gradient estimation changed model or accumulated parameter gradients")
        means = {name: {parameter: torch.stack([item["gradients"][name][parameter] for item in estimates]).mean(0)
                       for parameter in c.PARAMETERS}
                 for name in (*c.ARMS, "centered_cycle")}
        selected = means[binding["arm"]]
        c.require(all(not value.requires_grad and value.dtype == torch.float64 and value.device.type == "cpu"
                      and bool(torch.isfinite(value).all()) for value in selected.values()), "Invalid raw ascent vector")
        score_bound = math.sqrt(before["actor_uniform_score_square_bound"])
        bound = 2*c.HORIZON*score_bound if binding["arm"] == "root_success" else c.MAX_ROOTS*c.HORIZON*score_bound/3
        summary = estimator.gradient_summary(selected)
        c.require(summary["L2"] <= bound*(1+2048*torch.finfo(torch.float64).eps), "Raw vector exceeds deterministic bound")
        vector_packet = durable_packet(root / "RAW_ASCENT_GRADIENTS.pt", {"mean_gradients": means,
            "selected_arm": binding["arm"], "selected_raw_gradient": selected,
            "estimator_result_sha256": [row["result_sha256"] for row in estimates]})
        named = [(name, parameter) for name, parameter in model.named_parameters() if name in c.PARAMETERS]
        old_parameters = {name: parameter.detach().clone() for name, parameter in named}
        c.write_json(root / "BEFORE_OPTIMIZER.json", {"optimizer": c.OPTIMIZER,
            "mean_gradient_summaries": {name: estimator.gradient_summary(value) for name, value in means.items()},
            "raw_gradient_packet": vector_packet, "used_parameters": list(c.PARAMETERS),
            "raw_ascent_vector_not_clipped_or_normalized": True,
            "two_estimates_independent_conditional_on_current_model": True,
            "same_path_three_estimators_not_three_replicates": True,
            "zero_cap_success_vector_is_tensor_zero_not_missing_gradient": True})
        for name, parameter in named:
            parameter.grad = selected[name].clone()
        c.write_json(root / "OPTIMIZER_ATTEMPT.json", {"step": step, "execution_key": execution_key,
            "before_checkpoint_payload_sha256": before_checkpoint["payload_sha256"], "optimizer_step_attempted": True})
        attempted = True
        optimizer.step(); returned = True
        optimizer.zero_grad(set_to_none=True)
        c.require(frozen_identity(model) == frozen_sha256 and torch.equal(global_rng, torch.get_rng_state()),
                  "SGD changed frozen generator/first-layer/buffers or process-global RNG")
        with torch.no_grad():
            expected_after = {name: value.clone().add_(-selected[name], alpha=-c.OPTIMIZER["lr"])
                              for name, value in old_parameters.items()}
        c.require(all(torch.equal(parameter, expected_after[name]) for name, parameter in named),
                  "Actual fixed SGD ascent differs from its registered tensor rule")
        c.require(all(q.tensor_digest(parameter[5:]) == q.tensor_digest(old_parameters[name][5:])
                      for name, parameter in named), "Illegal STOP/verification logits changed despite zero score")
        row = {"step": step, "arm": binding["arm"], "execution_key": execution_key,
            "estimator_result_sha256": [item["result_sha256"] for item in estimates],
            "raw_ascent_gradient_payload_sha256": vector_packet["payload_sha256"],
            "used_parameters": list(c.PARAMETERS), "optimizer_step_returned": True, "optimizer_updates": 1}
        updated_history = [*copy.deepcopy(history), row]
        validate_state(model, optimizer, updated_history, step, binding)
        parent = {"checkpoint_file_sha256": before_checkpoint["file_sha256"],
                  "checkpoint_payload_sha256": before_checkpoint["payload_sha256"], "admitted_predecessor": predecessor}
        after = save_checkpoint(model, optimizer, updated_history, binding=binding, completed=step,
            initial_identity=initial_identity, frozen_sha256=frozen_sha256, parent=parent,
            path=root / "COMPLETE_CHECKPOINT.pt")
        committed = True
        counts = {name: sum(item["receipt"]["counts"][name] for item in estimates)
                  for name in estimates[0]["receipt"]["counts"]}
        result = {"schema": c.PROFILE + ".step", "status": "complete_original_update", "binding": binding,
            "execution_key": execution_key, "step": step, "before_checkpoint": before_checkpoint,
            "after_checkpoint": after, "initial_numerical_sha256": initial_identity,
            "frozen_parameters_and_buffers_sha256": frozen_sha256,
            "estimator_result_sha256": row["estimator_result_sha256"], "completed_estimates": c.ESTIMATES_PER_STEP,
            "counts": {**counts, "optimizer_updates": 1}, "raw_gradient_packet": vector_packet,
            "raw_gradient_summary": summary, "deterministic_raw_gradient_norm_bound": bound,
            "actual_actor_parameter_displacement_L2": math.sqrt(math.fsum(float((p-old_parameters[n]).square().sum())
                                                               for n, p in named)),
            "changed_actor_tensor_names": [name for name, p in named if q.tensor_digest(p) != q.tensor_digest(old_parameters[name])],
            "model_before": before, "model_after": actor.model_identity(model), "all_accumulated_gradients_None": True,
            "TRAIN_namespace": c.data_law("TRAIN")["namespace"], "validation_opened": False, "TEST_opened": False,
            "common_innovations_after_model_divergence_do_not_mean_same_trajectories": True,
            "changing_parameter_steps_are_not_variance_replicates_or_training_benefit_proof": True,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
            "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_receipt": time.perf_counter()-started,
            "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        c.write_json(root / "STEP.json", result)
        return result
    except BaseException as error:
        failed_state, capture_error = None, None
        try:
            failed_state = durable_packet(root / "FAILED_LIVE_STATE.pt", {"model": model.state_dict(),
                "buffers": dict(model.named_buffers()), "optimizer": optimizer.state_dict(),
                "gradients": {name: parameter.grad for name, parameter in model.named_parameters()},
                "history": history, "binding": binding, "optimizer_step_attempted": attempted,
                "optimizer_step_returned": returned, "complete_checkpoint_written": committed})
        except BaseException as capture:
            capture_error = {"exception": type(capture).__name__, "message": str(capture)}
        c.write_json(root / "FAILED.json", {"schema": c.PROFILE + ".failed-step", "execution_key": execution_key,
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "completed_estimates": len(estimates), "optimizer_step_attempted": attempted,
            "optimizer_step_returned": returned, "complete_checkpoint_written": committed,
            "failed_live_state": failed_state, "failed_state_capture_error": capture_error,
            "partial_checkpoint_admissible": False, "all_existing_failure_prefix_retained": True,
            "automatic_retry_or_replacement": False})
        raise
