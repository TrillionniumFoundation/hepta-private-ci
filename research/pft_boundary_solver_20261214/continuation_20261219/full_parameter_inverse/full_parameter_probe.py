"""Registered two-output autograd probe over every parent-model parameter."""

import hashlib
from pathlib import Path
import time

import numpy as np

from inverse_math import (array_sha, gram_admission, gram_from_blocks, method_coefficients,
                          require, residual_diagnostics, target_admission)


def file_sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def save_arrays(path, arrays):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    with np.load(path, allow_pickle=False) as saved:
        require(set(saved.files) == set(arrays), "observation artifact keys changed")
        for name, expected in arrays.items():
            actual = saved[name]
            require(actual.dtype == expected.dtype and actual.shape == expected.shape and actual.tobytes() == expected.tobytes(),
                    "observation artifact word readback mismatch: " + name)
    return {"filename": Path(path).name, "sha256": file_sha(path), "file_bytes": Path(path).stat().st_size,
            "array_bytes": sum(value.nbytes for value in arrays.values()), "exact_readback_verified": True}


def save_jacobian(output, blocks):
    directory = Path(output) / "JACOBIAN_BLOCKS"
    directory.mkdir(exist_ok=False)
    records = []
    for index, (name, block) in enumerate(blocks.items()):
        path = directory / (str(index).zfill(4) + ".npy")
        with path.open("xb") as stream:
            np.save(stream, block, allow_pickle=False)
        actual = np.load(path, allow_pickle=False, mmap_mode="r")
        require(actual.dtype == block.dtype and actual.shape == block.shape and array_sha(actual) == array_sha(block),
                "Jacobian artifact readback mismatch: " + name)
        records.append({"name": name, "filename": "JACOBIAN_BLOCKS/" + path.name,
                        "sha256": file_sha(path), "file_bytes": path.stat().st_size,
                        "array_sha256": array_sha(block), "shape": list(block.shape), "exact_readback_verified": True})
        del actual
    return records


def collect_observation(model, contexts, labels, protocol, counts, stage, with_grad):
    import torch
    require(len(contexts) == len(labels) and 0 < len(labels) <= protocol["batch"], "registered single-batch observation required")
    record = counts.setdefault("forward_stages", {}).setdefault(stage,
        {"calls_started": 0, "calls_completed": 0, "prompts_started": 0, "input_token_visits_started": 0,
         "wall_seconds": 0.0, "cpu_seconds": 0.0, "autograd_graph": with_grad})
    record["calls_started"] += 1
    record["prompts_started"] += len(contexts)
    record["input_token_visits_started"] += int(contexts.size)
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        tokens = torch.from_numpy(contexts.copy())
        label_tensor = torch.from_numpy(labels.copy())
        context = torch.enable_grad() if with_grad else torch.inference_mode()
        with context:
            result = model(input_ids=tokens, use_cache=False, return_dict=True,
                           output_hidden_states=False, logits_to_keep=1)
            require(result.logits.shape == (len(labels), 1, protocol["vocabulary"]), "canonical full-vocabulary output shape mismatch")
            logits = result.logits[:, -1, :]
            require(logits.dtype == torch.float32 and torch.isfinite(logits).all().item(), "forward logits must be finite F32")
            log_probs = torch.log_softmax(logits.to(dtype=torch.float64), dim=-1)
            observed = log_probs[torch.arange(len(labels)), label_tensor]
            require(torch.isfinite(observed).all().item(), "nonfinite label log probability")
            if with_grad:
                require(observed.requires_grad, "full-parameter observation has no autograd graph")
        record["calls_completed"] += 1
        return observed, logits.detach().cpu().numpy().copy()
    finally:
        record["wall_seconds"] += time.perf_counter() - wall
        record["cpu_seconds"] += time.process_time() - cpu


def full_jacobian(observations, parameters, counts):
    import torch
    names, tensors = list(parameters), tuple(parameters.values())
    require(all(value.requires_grad for value in tensors), "every canonical named parameter must require gradients")
    blocks = {name: np.empty((2, *tuple(value.shape)), dtype=np.float64) for name, value in parameters.items()}
    record = counts.setdefault("autograd", {"calls_started": 0, "calls_completed": 0,
        "parameter_blocks_requested": 0, "unused_blocks_materialized_as_zero": [], "wall_seconds": 0.0, "cpu_seconds": 0.0})
    for row in range(2):
        wall, cpu = time.perf_counter(), time.process_time()
        record["calls_started"] += 1
        record["parameter_blocks_requested"] += len(tensors)
        try:
            gradients = torch.autograd.grad(observations[row], tensors, retain_graph=row == 0,
                create_graph=False, allow_unused=True, materialize_grads=False)
            require(len(gradients) == len(tensors), "autograd omitted parameter slots")
            for name, tensor, gradient in zip(names, tensors, gradients):
                if gradient is None:
                    blocks[name][row].fill(0.0)
                    record["unused_blocks_materialized_as_zero"].append({"output_row": row, "name": name})
                else:
                    require(not gradient.is_sparse and gradient.dtype == torch.float32 and tuple(gradient.shape) == tuple(tensor.shape),
                            "unexpected parameter gradient representation: " + name)
                    value = gradient.detach().cpu().numpy()
                    require(bool(np.all(np.isfinite(value))), "nonfinite parameter gradient: " + name)
                    blocks[name][row] = value
            del gradients
            record["calls_completed"] += 1
        finally:
            record["wall_seconds"] += time.perf_counter() - wall
            record["cpu_seconds"] += time.process_time() - cpu
    require(all(value.grad is None for value in tensors), "autograd.grad unexpectedly accumulated parameter gradients")
    return blocks


def run_probe(model, identity, panels, protocol, forward_helpers, output, counts, progress):
    wall, cpu = time.perf_counter(), time.process_time()
    selected = panels["adaptation_calibration"]
    observed_indices = np.asarray(protocol["observation_rows"], dtype=np.int64)
    contexts, labels = selected["contexts"][observed_indices], selected["labels"][observed_indices]
    protected = panels["protection_calibration"]
    protection_indices = np.asarray(protocol["protection_rows"], dtype=np.int64)
    px, py = protected["contexts"][protection_indices], protected["labels"][protection_indices]
    arms = {}
    try:
        progress["stage"] = "parent_protection_forward"
        _, parent_protection_logits = collect_observation(model, px, py, protocol, counts, progress["stage"], False)
        identity.restore("after_parent_protection")
        progress["stage"] = "full_parameter_jacobian"
        identity.enable_all_parameter_gradients()
        observations, parent_logits = collect_observation(model, contexts, labels, protocol, counts, progress["stage"], True)
        parent_values = observations.detach().cpu().numpy().copy()
        blocks = full_jacobian(observations, identity.parameters, counts)
        del observations
        identity.restore("after_full_parameter_jacobian")
        progress["stage"] = "gram_and_parent_artifacts"
        gram, contributions = gram_from_blocks(blocks)
        decision = gram_admission(gram, protocol["rank_relative_tolerance"], protocol["condition_limit"])
        jacobian_artifacts = save_jacobian(output, blocks)
        parent_panel, parent_metrics = forward_helpers.score_panel(parent_protection_logits, py, batch=protocol["batch"])
        parent_arrays = {"observation_contexts": contexts, "observation_labels": labels,
            "observation_logits": parent_logits, "observation_log_probs": parent_values,
            "protection_contexts": px, "protection_labels": py, "protection_logits": parent_protection_logits,
            "gram": gram, **{"protection_" + key: value for key, value in parent_metrics.items()}}
        parent_artifact = save_arrays(Path(output) / "PARENT_OBSERVATIONS.npz", parent_arrays)
        forward_helpers.write_json(Path(output) / "JACOBIAN.json", {"gram": gram.tolist(), "admission": decision,
            "per_parameter": contributions, "artifacts": jacobian_artifacts,
            "all_canonical_named_parameters_included": True, "F64_jacobian_bytes": sum(value.nbytes for value in blocks.values()),
            "F32_autograd_values_promoted_to_F64": True, "jacobian_error_bound_known": False})
        for arm in protocol["arms"]:
            for method in protocol["methods"]:
                name = arm["name"] + "__" + method
                arm_wall, arm_cpu = time.perf_counter(), time.process_time()
                progress["stage"] = name + "/admission"
                target, target_info = target_admission(parent_values, arm["epsilon"])
                requested = np.asarray(arm["r"], dtype=np.float64)
                require(np.array_equal(requested, np.full(2, arm["epsilon"])), "registered arm increment mismatch")
                coefficient_wall, coefficient_cpu = time.perf_counter(), time.process_time()
                coefficients, method_info = method_coefficients(method, gram, requested, decision)
                coefficient_cost = {"wall_seconds": time.perf_counter() - coefficient_wall,
                                    "cpu_seconds": time.process_time() - coefficient_cpu}
                report = {"name": name, "method": method, "epsilon": arm["epsilon"], "requested_change": requested.tolist(),
                          "target_admission": target_info, "gram_admission": decision, "method_admission": method_info,
                          "coefficient_cost": coefficient_cost, "evaluated": False}
                if not method_info["admitted"] or not target_info["admitted"]:
                    report["status"] = "not_admitted"
                    arms[name] = report
                    forward_helpers.write_json(Path(output) / (name + ".json"), report)
                    continue
                progress["stage"] = name + "/installation"
                with identity.install(blocks, coefficients, name) as installed:
                    progress["stage"] = name + "/observation_forward"
                    actual, actual_logits = collect_observation(model, contexts, labels, protocol, counts, progress["stage"], False)
                    actual_values = actual.detach().cpu().numpy().copy()
                    progress["stage"] = name + "/protection_forward"
                    _, protection_logits = collect_observation(model, px, py, protocol, counts, progress["stage"], False)
                    protection_report, protection_metrics = forward_helpers.score_panel(protection_logits, py, parent_protection_logits, protocol["batch"])
                    protection_report["nll_change"] = protection_report["nll"] - parent_panel["nll"]
                    diagnostic = residual_diagnostics(parent_values, actual_values, requested, installed["summary"])
                    arrays = {"observation_logits": actual_logits, "observation_log_probs": actual_values,
                              "target_log_probs": target, "parameter_combination_coefficients": coefficients,
                              "protection_logits": protection_logits,
                              **{"protection_" + key: value for key, value in protection_metrics.items()}}
                progress["stage"] = name + "/artifact"
                artifact = save_arrays(Path(output) / (name + "_OBSERVATIONS.npz"), arrays)
                report.update(status="evaluated", evaluated=True, parent_log_probs=parent_values.tolist(),
                    actual_log_probs=actual_values.tolist(), coefficients=coefficients.tolist(),
                    gram_prediction_residual=(gram @ coefficients - requested).tolist(), installation=installed,
                    diagnostics=diagnostic, protection=protection_report, artifact=artifact,
                    parent_restoration_verified=installed["restoration_verified"],
                    wall_seconds=time.perf_counter() - arm_wall, cpu_seconds=time.process_time() - arm_cpu)
                arms[name] = report
                forward_helpers.write_json(Path(output) / (name + ".json"), report)
        counts["probe_forward_totals"] = {key: sum(record[key] for record in counts.get("forward_stages", {}).values())
            for key in ("calls_started", "calls_completed", "prompts_started", "input_token_visits_started")}
        report = {"complete": True, "all_registered_arms_evaluated": all(arm["evaluated"] for arm in arms.values()),
            "observation_rows": observed_indices.tolist(), "observation_labels": labels.tolist(),
            "protection_rows": protection_indices.tolist(), "parent_log_probs": parent_values.tolist(),
            "parent_protection": parent_panel, "parent_artifact": parent_artifact,
            "gram": gram.tolist(), "gram_admission": decision, "jacobian_artifacts": jacobian_artifacts,
            "per_parameter_gram": contributions, "arms": arms, "counts": counts,
            "parameter_field_metric": "identity over all canonical named parameter entries",
            "F64_jacobian_bytes": sum(value.nbytes for value in blocks.values()),
            "parent_snapshot_bytes": identity.parent_parameter_bytes + identity.parent_buffer_bytes,
            "uniform_hessian_or_jacobian_error_bound_claim": False, "historical_weight_recovery_claim": False,
            "whole_model_global_optimum_claim": False, "fresh_holdout_claim": False, "final_data_loaded": False,
            "standard_multistep_backprop_training_speed_comparison": False, "jacobian_construction_shared_between_methods": True}
    finally:
        identity.restore("outer_probe_finally")
    report.update(full_parent_state_restored=identity.check_parent(), state_identity=identity.metadata(),
                  wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
    return report
