"""One complete, independently retained optimizer update; no provider calls.

Frozen paired/global-data-law estimators supply all native generation, raw
gradients and canonical media. This worker adds coefficient chronology, Adam,
complete checkpoints and explicit failure-prefix preservation. Three changing
parameter states are not interpreted as a gradient-variance experiment.
"""

import copy
import math
from pathlib import Path
import resource
import time
import traceback

import torch

import paired_global_objective_v1 as q
import paired_global_multiplier_v1 as multiplier
from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import HEAD_PREFIXES
from paired_diagnostic_checkpoint_v1 import (
    durable_packet, numerical_identity, save_checkpoint, validate_state,
)
from paired_diagnostic_contract_v1 import (
    PROFILE, SCHEDULE, STEP_COUNTS, TRAIN_CASES, fsync_directory, require, sha, write_json,
)


def gradient_summary(gradients):
    groups = {}
    for name, value in gradients.items():
        row = groups.setdefault(name.split(".")[0], {"used_tensors": 0, "None_tensors": 0, "squared_L2": 0.})
        if value is None:
            row["None_tensors"] += 1
        else:
            row["used_tensors"] += 1
            row["squared_L2"] = math.fsum((row["squared_L2"], float(value.square().sum())))
    for row in groups.values():
        row["L2"] = math.sqrt(row["squared_L2"])
    return {"L2": math.sqrt(math.fsum(row["squared_L2"] for row in groups.values())), "groups": groups,
        "raw_vector_retained_for_direction_comparisons": True,
        "changing_parameter_steps_used_as_variance_estimate": False}


def run_step(model, optimizer, history, *, binding, initial_identity, base_source_manifest,
             original_execution_key, predecessor, before_checkpoint, output):
    started, cpu = time.perf_counter(), time.process_time()
    root = Path(output).resolve(); root.mkdir(parents=True, exist_ok=False)
    fsync_directory(root.parent); fsync_directory(root)
    completed = len(history); step = completed + 1
    require(1 <= step <= 3 and (predecessor is None) == (step == 1), "Only the next complete original update may execute")
    require(not root.is_relative_to(Path(base_source_manifest).resolve().parent)
            and not root.is_relative_to(Path(q.__file__).resolve().parent)
            and not root.is_relative_to(Path(__file__).resolve().parent), "An update cannot modify immutable scientific source")
    before = validate_state(model, optimizer, history, completed, binding)
    global_rng = torch.get_rng_state().clone()
    if completed == 0:
        require(before_checkpoint is None and numerical_identity(model, optimizer) == initial_identity,
                "All three arms must begin from the same exact ancestor and empty Adam state")
        before_checkpoint = save_checkpoint(model, optimizer, history, binding, 0, initial_identity, None,
                                            root / "INITIAL_CHECKPOINT.pt")
    else:
        require(before_checkpoint["bindings"] == binding and before_checkpoint["completed_updates"] == completed
                and before_checkpoint["numerical_state_sha256"] == numerical_identity(model, optimizer)
                and before_checkpoint["initial_numerical_sha256"] == initial_identity,
                "Live state differs from the admitted complete cold predecessor")
    write_json(root / "CLAIM.json", {"profile": PROFILE, "bindings": binding, "step": step,
        "counter": completed, "original_execution_key": original_execution_key, "predecessor": predecessor,
        "before_checkpoint": before_checkpoint, "planned_counts": STEP_COUNTS,
        "global_torch_rng_before_sha256": q.tensor_digest(global_rng), "automatic_retry": False})
    attempted, returned, committed = False, False, False
    batches, root_result, selected = {}, None, None
    try:
        law = q.data_law("DIAGNOSTIC_TRAIN", TRAIN_CASES)
        arm = binding["arm"]
        roles = ("BASELINE",) if arm == "proper_k8_r2" else ("D", "NORMALIZER")
        for role in roles:
            batches[role] = q.estimate_global_q(model, law, SCHEDULE, source_manifest=base_source_manifest,
                role=role, study_seed=binding["study_seed"], counter=completed, output=root / role)
        if arm == "proper_k8_r2":
            multiplier.verify_packet(batches["BASELINE"])
            d = batches["BASELINE"]["D"]; coefficient, current = 1., None
        else:
            root_result = multiplier.multiply_global_fixed12(batches["D"], batches["NORMALIZER"], root / "CURRENT_A12")
            d = batches["D"]["D"]; current = root_result["receipt"]["A_K"]
            coefficient = current if arm == "fresh_harmonic" else (1. if completed == 0 else history[-1]["current_A12"])
        counts = {name: sum(batch["receipt"]["counts"][name] for batch in batches.values())
                  for name in ("generator_particles", "gradient_graphs", "core_transitions", "media_files")}
        require(counts == {k: v for k, v in STEP_COUNTS.items() if k != "optimizer_updates"}, "Incomplete native update population")
        require(q.validate_model(model) == before and all(p.grad is None for p in model.parameters()),
                "Frozen gradient estimation changed model, flags or accumulated None gradients")
        named = [(name, parameter) for name, parameter in model.named_parameters() if parameter.requires_grad]
        require(list(d) == [name for name, _ in named], "Raw gradient membership/order differs from generator Adam")
        with torch.no_grad():
            selected = {name: None if value is None else coefficient*value for name, value in d.items()}
        for name, parameter in named:
            value = selected[name]
            require(value is None or (value.shape == parameter.shape and value.dtype == torch.float64
                    and value.device.type == "cpu" and not value.requires_grad and bool(torch.isfinite(value).all())),
                    "Nonfinite or mismatched minimizing gradient; no clipping/substitution of bad raw values")
        selected_packet = durable_packet(root / "RAW_MINIMIZING_GRADIENT.pt", selected)
        d_summary, selected_summary = gradient_summary(d), gradient_summary(selected)
        used = [name for name, _ in named if selected[name] is not None]
        frozen_before = {name: q.tensor_digest(p) for name, p in model.named_parameters() if name.startswith(HEAD_PREFIXES)}
        unused_before = {name: {"parameter": q.tensor_digest(p), "Adam": q.tensor_digest(optimizer.state.get(p))}
                         for name, p in named if selected[name] is None}
        all_before = {name: q.tensor_digest(p) for name, p in named}
        for name, parameter in named:
            parameter.grad = None if selected[name] is None else selected[name].clone()
        raw_norm = torch.nn.utils.clip_grad_norm_([p for _, p in named], 5., error_if_nonfinite=True)
        clipped = {name: None if p.grad is None else p.grad.detach().clone() for name, p in named}
        clipped_packet = durable_packet(root / "CLIPPED_MINIMIZING_GRADIENT.pt", clipped)
        write_json(root / "BEFORE_OPTIMIZER.json", {"used_coefficient": coefficient, "current_A12": current,
            "coefficient_source": "constant_one" if arm == "proper_k8_r2" or arm == "predictable_coefficient" and completed == 0
                else ("current_independent_normalizer" if arm == "fresh_harmonic" else "immediate_complete_previous_update_A12"),
            "raw_D": d_summary, "raw_minimizing_gradient": selected_summary,
            "selected_packet": selected_packet, "clipped_packet": clipped_packet, "used_parameters": used,
            "raw_L2_returned_by_clip": float(raw_norm), "clipped_gradient": gradient_summary(clipped),
            "None_gradients_not_replaced_by_zeros": True, "clip_and_Adam_update_not_claimed_unbiased": True})
        attempted = True
        write_json(root / "OPTIMIZER_ATTEMPT.json", {"step": step, "original_execution_key": original_execution_key,
            "before_checkpoint_payload_sha256": before_checkpoint["payload_sha256"], "optimizer_step_attempted": True})
        optimizer.step(); returned = True
        optimizer.zero_grad(set_to_none=True)
        require(all(q.tensor_digest(p) == frozen_before[name] for name, p in model.named_parameters() if name in frozen_before),
                "Optimizer changed frozen actor or critic parameters")
        require(all(q.tensor_digest(p) == unused_before[name]["parameter"]
                    and q.tensor_digest(optimizer.state.get(p)) == unused_before[name]["Adam"]
                    for name, p in named if name in unused_before), "Adam changed an actual None-gradient parameter or its state")
        require(torch.equal(torch.get_rng_state(), global_rng), "Update polluted process-global Torch RNG")
        row = {"step": step, "counter": completed, "arm": arm, "original_execution_key": original_execution_key,
            "used_parameters": used, "used_coefficient": coefficient, "current_A12": current,
            "batch_result_sha256": {role: batch["result_sha256"] for role, batch in batches.items()},
            "current_A12_result_sha256": None if root_result is None else root_result["result_sha256"],
            "minimizing_gradient_payload_sha256": selected_packet["payload_sha256"],
            "clipped_gradient_payload_sha256": clipped_packet["payload_sha256"],
            "optimizer_step_returned": True, "optimizer_updates": 1}
        updated_history = [*copy.deepcopy(history), row]
        validate_state(model, optimizer, updated_history, step, binding)
        parent = {"checkpoint_file_sha256": before_checkpoint["file_sha256"],
            "checkpoint_payload_sha256": before_checkpoint["payload_sha256"], "admitted_predecessor": predecessor}
        after = save_checkpoint(model, optimizer, updated_history, binding, step, initial_identity, parent,
                                root / "COMPLETE_CHECKPOINT.pt")
        committed = True
        receipt = {"schema": PROFILE + ".step", "status": "complete", "bindings": binding,
            "step": step, "counter": completed, "execution_key": original_execution_key, "predecessor": predecessor,
            "before_checkpoint": before_checkpoint, "after_checkpoint": after, "initial_numerical_sha256": initial_identity,
            "counts": {**counts, "optimizer_updates": 1},
            "data_draws": sum(b["receipt"]["counts"]["data_draws"] for b in batches.values()),
            "source_constructor_calls": sum(len(b["receipt"]["groups"]) for b in batches.values()),
            "batch_result_sha256": row["batch_result_sha256"], "current_A12_result_sha256": row["current_A12_result_sha256"],
            "used_coefficient": coefficient, "current_A12": current,
            "X": {role: batch["X"] for role, batch in batches.items()},
            "raw_D": d_summary, "raw_minimizing_gradient": selected_summary,
            "clipped_gradient": gradient_summary(clipped), "raw_L2_returned_by_clip": float(raw_norm),
            "used_parameter_names": used, "actual_None_parameter_names": list(unused_before),
            "changed_generator_parameter_names": [name for name, p in named if q.tensor_digest(p) != all_before[name]],
            "unused_parameter_and_Adam_bytes_unchanged": True, "frozen_actor_critic_bytes_unchanged": True,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
            "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "logical_owned_RNG_counter_advanced_once": True, "process_global_RNG_not_a_training_stream": True,
            "TRAIN_namespace": law["namespace"], "TEST_opened": False, "validation_opened": False,
            "data_case_matching_across_arms_is_intentional": True,
            "baseline_generation_streams_distinct_from_D": arm == "proper_k8_r2",
            "fresh_predictable_stream_coupling_is_intentional": arm != "proper_k8_r2",
            "parameter_changing_steps_are_not_gradient_variance_replicates": True,
            "exact_H_gradient_or_normalized_CE_claimed": False, "dynamic_control_or_training_superiority_claimed": False,
            "predictable_coefficient_claims_current_H_gradient": False,
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_receipt": time.perf_counter()-started,
            "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "files": {p.relative_to(root).as_posix(): {"bytes": p.stat().st_size, "sha256": sha(p)}
                      for p in sorted(root.rglob("*")) if p.is_file()}}
        write_json(root / "STEP.json", receipt)
        return receipt
    except BaseException as error:
        failed_state, capture_error = None, None
        try:
            failed_state = durable_packet(root / "FAILED_LIVE_STATE.pt", {"model": model.state_dict(),
                "buffers": dict(model.named_buffers()), "optimizer": optimizer.state_dict(),
                "accumulated_gradients": {n: p.grad for n, p in model.named_parameters()},
                "original_history": history, "bindings": binding, "optimizer_step_attempted": attempted,
                "optimizer_step_returned": returned, "complete_checkpoint_written": committed})
        except BaseException as capture:
            capture_error = {"exception": type(capture).__name__, "message": str(capture)}
        write_json(root / "FAILED.json", {"schema": PROFILE + ".failed-step", "step": step,
            "execution_key": original_execution_key, "bindings": binding, "exception": type(error).__name__,
            "message": str(error), "traceback": traceback.format_exc(), "optimizer_step_attempted": attempted,
            "optimizer_step_returned": returned, "complete_checkpoint_written": committed,
            "failed_live_state": failed_state, "failed_state_capture_error": capture_error,
            "partial_prefix_admissible_for_continuation": False, "automatic_retry_or_resample": False,
            "all_existing_failure_prefix_files_retained": True})
        raise
