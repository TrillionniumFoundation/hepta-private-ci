"""A frozen stored-head repair, committed before independent full-model validation."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def jsonable(value):
    if isinstance(value, dict):
        return {key: jsonable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [jsonable(item) for item in value]
    return value.tolist() if hasattr(value, "tolist") else value


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(jsonable(value), stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def save_arrays(np, path, **arrays):
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())


def validate_registration(source, model_path):
    """Bind every required input/helper and the original checkpoint before use."""
    freeze_path = source / "SOURCE_FREEZE.json"
    freeze = json.loads(freeze_path.read_text())
    protocol = json.loads((source / "PROTOCOL.json").read_text())
    manifest = json.loads((source / "INPUTS.json").read_text())
    required = {"run_model_experiment.py", "refinement.py", "execute_registered.py", "PROTOCOL.json",
                "INPUTS.json", "../probability_boundary/run_model_experiment.py"}
    for entry in manifest["files"].values():
        required.add(entry["path"])
        if freeze["files"].get(entry["path"]) != entry["sha256"]:
            raise ValueError("manifest input is not identically bound by the freeze: " + entry["path"])
    missing = required.difference(freeze["files"])
    if missing:
        raise ValueError("required frozen sources are missing: " + ", ".join(sorted(missing)))
    for name, expected in freeze["files"].items():
        if digest(source / name) != expected:
            raise ValueError("frozen source/input differs: " + name)
    inherited_path = manifest["files"]["inherited_source_freeze"]["path"]
    if inherited_path != "../output_margin/SOURCE_FREEZE.json":
        raise ValueError("the inherited checkpoint identity source was replaced")
    inherited = json.loads((source / inherited_path).read_text())
    expected_model_files = {"config.json", "generation_config.json", "model.safetensors",
        "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json"}
    if set(inherited["model"]) != expected_model_files or freeze["model"] != inherited["model"]:
        raise ValueError("model mapping is not the exact inherited six-file checkpoint identity")
    for name, expected in freeze["model"].items():
        if digest(model_path / name) != expected:
            raise ValueError("frozen model file differs: " + name)
    return freeze, digest(freeze_path), protocol, manifest


def layout_matches(layout, protocol):
    return (layout["shape"] == protocol["layout"]["view_shape"]
        and layout["stride"] == protocol["layout"]["view_stride_in_elements"]
        and layout["dtype"] == "torch.float32"
        and layout["weight_shape"] == protocol["head_shape"]
        and layout["weight_stride"] == protocol["layout"]["weight_stride_in_elements"]
        and layout["weight_dtype"] == "torch.float32")


def full_model_validation(source, model_path, output, protocol, manifest, committed, committed_sha,
                          saved_p, helper_logits, parent_head_sha, report, np, torch, deadline):
    """No correction or selection occurs here; only the committed rows are used."""
    from transformers import GPTNeoXForCausalLM
    from refinement import protection_metrics, passes, row_digest
    helper_path = source / "../probability_boundary/run_model_experiment.py"
    spec = importlib.util.spec_from_file_location("frozen_probability_model_helpers", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    selected_path = output / "selected_candidate.npz"
    commitment_path = output / "SELECTION_COMMITTED.json"
    if digest(commitment_path) != committed_sha or json.loads(commitment_path.read_text()) != committed:
        raise ValueError("disk selection commitment differs before full-model validation")
    if digest(selected_path) != committed["selected_candidate_sha256"]:
        raise ValueError("committed candidate changed before full-model validation")
    with np.load(selected_path, allow_pickle=False) as selected:
        rows = selected["selected_rows"].copy()
        initial = selected["initial_rows"].copy()
        writable = selected["writable"].copy()
    # Retention arrays are first read only after the selection commitment.
    with np.load(source / manifest["files"]["shared_inputs"]["path"], allow_pickle=False) as archive:
        inputs = {name: archive[name].copy() for name in ["protection_contexts", "protection_labels",
            "case_03_prompt", "case_03_target", "holdout_contexts", "holdout_labels"]}
    loading = time.monotonic()
    model = GPTNeoXForCausalLM.from_pretrained(str(model_path), local_files_only=True,
        use_safetensors=True, torch_dtype=torch.float32, attn_implementation="eager").eval()
    model.requires_grad_(False)
    if model.config.tie_word_embeddings or model.embed_out.weight.data_ptr() == model.gpt_neox.embed_in.weight.data_ptr():
        raise ValueError("full model does not have an untied output head")
    if model.embed_out.bias is not None or model.config.eos_token_id != 0:
        raise ValueError("unexpected output-head bias or EOS")
    runtime = helper.ActualModel(model, np, torch, deadline)
    parent_state, parent_head = runtime.state_digest(), model.embed_out.weight.detach().clone()
    layouts = []
    def record_layout(module, args):
        tensor = args[0]
        layouts.append({"shape": list(tensor.shape), "stride": list(tensor.stride()), "dtype": str(tensor.dtype),
            "weight_shape": list(module.weight.shape), "weight_stride": list(module.weight.stride()),
            "weight_dtype": str(module.weight.dtype)})
    handle = model.embed_out.register_forward_pre_hook(record_layout)
    index = torch.from_numpy(writable.copy())
    report.update(load_seconds=time.monotonic() - loading, parent_state_sha256=parent_state,
                  parent_full_head_matches_helper=row_digest(parent_head.numpy()) == parent_head_sha,
                  full_model_weight_shape=list(model.embed_out.weight.shape),
                  full_model_weight_stride=list(model.embed_out.weight.stride()),
                  full_model_weight_dtype=str(model.embed_out.weight.dtype),
                  selection_commit_sha256=committed_sha,
                  selection_was_committed_before_model_loading=True, installations=[])
    failure = None
    try:
        actual_p, parent_logits = runtime.panel(inputs["protection_contexts"])
        _, parent_retention = runtime.panel(inputs["holdout_contexts"])
        parent_layout = layouts[0]
        report["parent_feature_bytes_match_saved"] = row_digest(actual_p) == row_digest(saved_p)
        report["protected_head_layout"] = parent_layout
        report["protected_head_layout_matches_registered"] = layout_matches(parent_layout, protocol)
        actual_arrays = {"protection_hidden": actual_p, "parent_logits": parent_logits}
        for role, installed in [("original_failed", initial), ("selected", rows)]:
            arm = {"role": role, "evaluated": False}
            report["installations"].append(arm)
            arm_failure = None
            try:
                with torch.no_grad():
                    model.embed_out.weight.index_copy_(0, index, torch.from_numpy(installed))
                words = model.embed_out.weight[index].detach().numpy()
                if not np.array_equal(words.view(np.uint32), installed.view(np.uint32)):
                    raise ValueError("full-model installed words differ")
                layout_index = len(layouts)
                candidate_p, logits = runtime.panel(inputs["protection_contexts"])
                keep = protection_metrics(parent_logits, logits, inputs["protection_labels"], writable)
                arm.update(evaluated=True, protection=keep, protection_passed=passes(keep, protocol["protection_gate"]),
                           feature_bytes_unchanged=row_digest(candidate_p) == row_digest(actual_p),
                           protected_head_layout=layouts[layout_index],
                           protected_head_layout_matches_registered=layout_matches(layouts[layout_index], protocol))
                actual_arrays[role + "_logits"] = logits
                if role == "selected":
                    greedy = runtime.greedy(inputs["case_03_prompt"], inputs["case_03_target"], 0)
                    _, retained = runtime.panel(inputs["holdout_contexts"])
                    arm.update(greedy=greedy,
                        target_passed=greedy["exact_sequence_including_eos"] and min(greedy["target_margins"]) >= 0.5,
                        retention=protection_metrics(parent_retention, retained, inputs["holdout_labels"], writable),
                        retention_used_for_selection=False)
            except BaseException as error:
                arm_failure, arm["error"] = error, repr(error)
            finally:
                try:
                    with torch.no_grad():
                        model.embed_out.weight.copy_(parent_head)
                    arm["parent_restored"] = runtime.state_digest() == parent_state
                except Exception as error:
                    arm["parent_restored"], arm["restoration_error"] = False, repr(error)
                if not arm["parent_restored"]:
                    if arm_failure is None:
                        arm_failure = RuntimeError("full-model parent state failed arm restoration")
            if arm_failure is not None:
                raise arm_failure
        comparison = {}
        for key in ["parent", "original_failed", "selected"]:
            observed = actual_arrays["parent_logits" if key == "parent" else key + "_logits"]
            reference = helper_logits[key]
            comparison[key] = {"bitwise_equal": row_digest(observed) == row_digest(reference),
                "max_abs_difference": float(np.max(np.abs(observed.astype(np.float64) - reference.astype(np.float64)))),
                "different_F32_words": int(np.count_nonzero(observed.view(np.uint32) != reference.view(np.uint32)))}
        report["head_helper_comparison"] = comparison
        old, selected_arm = report["installations"]
        report["original_protection_failure_reproduced"] = not old["protection_passed"]
        report["original_row_drift_matches_inherited"] = old["protection"]["row_max_logit_drift"] == manifest[
            "inherited_observation_used_to_select_this_posthoc_repair"]["protection_row_max_logit_drift"]
        report["helper_equivalence_verified"] = (report["parent_full_head_matches_helper"]
            and report["parent_feature_bytes_match_saved"] and report["protected_head_layout_matches_registered"]
            and all(arm["protected_head_layout_matches_registered"] for arm in report["installations"])
            and all(value["bitwise_equal"] for value in comparison.values()))
        report["full_model_joint_passed"] = selected_arm["target_passed"] and selected_arm["protection_passed"]
        report["repair_confirmed"] = (report["full_model_joint_passed"] and report["helper_equivalence_verified"]
            and report["original_protection_failure_reproduced"] and report["original_row_drift_matches_inherited"]
            and all(arm["feature_bytes_unchanged"] and arm["parent_restored"] for arm in report["installations"]))
        save_arrays(np, output / "FULL_MODEL_OBSERVATIONS.npz", **actual_arrays)
    except BaseException as error:
        failure, report["error"] = error, repr(error)
    finally:
        try:
            handle.remove()
            report["layout_hook_removed"] = True
        except Exception as error:
            report["layout_hook_removed"], report["layout_hook_removal_error"] = False, repr(error)
        try:
            with torch.no_grad():
                model.embed_out.weight.copy_(parent_head)
            report["final_parent_restored"] = runtime.state_digest() == parent_state
        except Exception as error:
            report["final_parent_restored"] = False
            report["final_restoration_error"] = repr(error)
        try:
            report["committed_candidate_unchanged"] = digest(selected_path) == committed["selected_candidate_sha256"]
        except Exception as error:
            report["committed_candidate_unchanged"], report["commit_verification_error"] = False, repr(error)
        try:
            report["commit_record_unchanged"] = digest(commitment_path) == committed_sha
        except Exception as error:
            report["commit_record_unchanged"], report["commit_record_verification_error"] = False, repr(error)
        report["model_counts"] = runtime.counter
        report["head_input_layouts"] = layouts
        report["model_counts_within_registered_limits"] = all(runtime.counter[key] <= maximum
            for key, maximum in protocol["resource_limit"]["full_model_count_limits"].items())
        if (not report["final_parent_restored"] or not report["committed_candidate_unchanged"]
                or not report["commit_record_unchanged"] or not report["layout_hook_removed"]
                or not report["model_counts_within_registered_limits"]):
            report["repair_confirmed"] = False
            if failure is None:
                failure = RuntimeError("full-model final restoration/commit integrity failed")
        if failure is not None:
            report["repair_confirmed"] = False
    if failure is not None:
        raise failure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    if not args.check_only and args.output is None:
        parser.error("--output is required for execution")
    started, cpu_started = time.monotonic(), time.process_time()
    source = Path(__file__).resolve().parent
    freeze, freeze_sha, protocol, manifest = validate_registration(source, args.model)
    if args.check_only:
        print(json.dumps({"source_freeze_sha256": freeze_sha, "source_input_model_bytes_verified": True,
                          "required_bindings_verified": True, "model_identity_matches_inherited": True,
                          "torch_imported": "torch" in sys.modules, "actual_head_or_model_calls": 0}, indent=2))
        return
    args.output.mkdir(exist_ok=False, parents=True)
    results = {"schema": "pft.stored-head-refinement-results.v1", "protocol": protocol["id"],
               "source_freeze_sha256": freeze_sha, "complete": False, "original_result_remains_failed": True,
               "old_files_written_by_this_runner": False, "cloud_jobs": 0, "reverse_ad_calls": 0,
               "original_QP_optimality_claim": False, "head_refinement": {}, "full_model_validation": {}}
    write_json(args.output / "STARTED.json", {"protocol": protocol["id"], "source_freeze_sha256": freeze_sha})
    failure, limits, np_errors = None, None, None
    try:
        import numpy as np
        import torch
        import transformers
        from safetensors import safe_open
        from threadpoolctl import threadpool_limits
        from refinement import refine_rows, row_digest
        for name, version in [("numpy", np.__version__), ("torch", torch.__version__), ("transformers", transformers.__version__)]:
            if version != protocol["runtime"][name]:
                raise ValueError("runtime version differs: " + name)
        results["environment"] = {"python": sys.version, "numpy": np.__version__,
            "torch": torch.__version__, "transformers": transformers.__version__}
        torch.set_num_threads(4)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        limits = threadpool_limits(limits=4)
        np_errors = np.seterr(over="raise", invalid="raise", divide="raise")
        deadline = started + protocol["resource_limit"]["whole_process_seconds"]
        with np.load(source / manifest["files"]["candidate"]["path"], allow_pickle=False) as archive:
            candidate = {name: archive[name].copy() for name in ["update", "parent_rows", "installed_rows", "protection_hidden", "writable", "targets"]}
        for name, value in candidate.items():
            expected = manifest["candidate_arrays"][name]
            if list(value.shape) != expected["shape"] or str(value.dtype) != expected["dtype"] or row_digest(value) != expected["sha256"]:
                raise ValueError("inherited candidate array differs: " + name)
        with np.load(source / manifest["files"]["shared_inputs"]["path"], allow_pickle=False) as archive:
            labels = archive["protection_labels"].copy()
        p, writable = candidate["protection_hidden"], candidate["writable"]
        if p.dtype != np.float32 or list(p.shape) != protocol["layout"]["view_shape"]:
            raise ValueError("saved protection features differ from registered F32 layout")
        expected_installation = (candidate["parent_rows"].astype(np.float64) + candidate["update"].T).astype(np.float32)
        if not np.array_equal(expected_installation.view(np.uint32), candidate["installed_rows"].view(np.uint32)):
            raise ValueError("inherited installed rows do not match their frozen proposal")
        head_loading = time.monotonic()
        with safe_open(str(args.model / "model.safetensors"), framework="pt", device="cpu") as tensors:
            file_head = tensors.get_tensor(protocol["head_tensor_key"])
        file_dtype = str(file_head.dtype)
        parent_head = file_head.to(dtype=torch.float32).contiguous()
        if list(parent_head.shape) != protocol["head_shape"] or not torch.isfinite(parent_head).all():
            raise ValueError("unexpected parent full-head shape or values")
        parent_head_sha = row_digest(parent_head.numpy())
        index = torch.from_numpy(writable.copy())
        if not np.array_equal(parent_head[index].numpy().view(np.uint32), candidate["parent_rows"].view(np.uint32)):
            raise ValueError("candidate parent rows differ from the pinned checkpoint")
        backing = torch.zeros(protocol["layout"]["backing_shape"], dtype=torch.float32)
        protected_view = backing[:, -1, :]
        protected_view.copy_(torch.from_numpy(p.copy()))
        if list(protected_view.stride()) != protocol["layout"]["view_stride_in_elements"]:
            raise ValueError("head helper input stride differs")
        working_head, calls, head_call_seconds = parent_head.clone(), 0, []
        if list(working_head.stride()) != protocol["layout"]["weight_stride_in_elements"]:
            raise ValueError("head helper weight stride differs")
        def observe(rows):
            nonlocal calls
            if time.monotonic() > deadline:
                raise TimeoutError("registered process budget exceeded")
            call_started = time.monotonic()
            with torch.inference_mode():
                working_head.index_copy_(0, index, torch.from_numpy(rows.copy()))
                if not np.array_equal(working_head[index].numpy().view(np.uint32), rows.view(np.uint32)):
                    raise ValueError("stored-head word readback differs")
                logits = torch.nn.functional.linear(protected_view, working_head, None)
            calls += 1
            readback = logits.numpy().copy()
            head_call_seconds.append(time.monotonic() - call_started)
            return readback
        parent_logits = observe(candidate["parent_rows"])
        trace_started = time.monotonic()
        trace = refine_rows(p, candidate["parent_rows"], candidate["installed_rows"], writable,
            parent_logits, labels, observe, protocol["protection_gate"],
            protocol["correction"]["max_attempts"], protocol["correction"]["relative_rank_cutoff"])
        selected_path = args.output / "selected_candidate.npz"
        save_arrays(np, selected_path, parent_rows=candidate["parent_rows"], initial_rows=candidate["installed_rows"],
            selected_rows=trace["selected_rows"], protection_hidden=p, writable=writable, targets=candidate["targets"])
        committed = {"schema": "pft.stored-head-selection-commit.v1", "selected_candidate_sha256": digest(selected_path),
            "selected_rows_sha256": row_digest(trace["selected_rows"]), "selected_step": trace["selected_step"],
            "selection_status": trace["status"], "fit_passed": trace["selected_fit_passed"],
            "full_model_loaded_before_commit": False, "retention_read_before_commit": False,
            "original_candidate_sha256": manifest["files"]["candidate"]["sha256"]}
        write_json(args.output / "SELECTION_COMMITTED.json", committed)
        directory_fd = os.open(args.output, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        committed_sha = digest(args.output / "SELECTION_COMMITTED.json")
        arrays, summaries = {}, []
        for attempt in trace["attempts"]:
            summaries.append({key: value for key, value in attempt.items() if key not in ["continuous_delta", "effective_delta", "rounded_rows"]})
            for key in ["continuous_delta", "effective_delta", "rounded_rows"]:
                arrays[f"attempt_{attempt['attempt']:02d}_{key}"] = attempt[key]
        save_arrays(np, args.output / "CORRECTION_ARRAYS.npz", **arrays)
        helper_logits = {"parent": parent_logits, "original_failed": trace["initial_logits"], "selected": trace["selected_logits"]}
        save_arrays(np, args.output / "HEAD_OBSERVATIONS.npz", **helper_logits)
        p64 = p.astype(np.float64)
        stored_initial_update = candidate["installed_rows"].astype(np.float64).T - candidate["parent_rows"].astype(np.float64).T
        stored_selected_update = trace["selected_rows"].astype(np.float64).T - candidate["parent_rows"].astype(np.float64).T
        residuals = {"proposal": p64 @ candidate["update"], "initial_stored": p64 @ stored_initial_update,
            "selected_stored": p64 @ stored_selected_update,
            "net_stored_correction": p64 @ (stored_selected_update - stored_initial_update)}
        save_arrays(np, args.output / "P_RESIDUALS.npz", **residuals)
        head_result = {key: value for key, value in trace.items() if key not in ["selected_rows", "initial_logits", "selected_logits", "attempts"]}
        head_result.update(attempts=summaries, stored_head_calls=calls,
            parent_full_head_sha256=parent_head_sha, source_tensor_dtype=file_dtype,
            head_loading_setup_and_parent_observation_seconds=trace_started - head_loading,
            head_call_seconds_including_install_readback=head_call_seconds,
            correction_and_commit_seconds=time.monotonic() - trace_started,
            original_F64_proposal_energy=float(np.sum(candidate["update"] ** 2) / 2),
            original_F64_proposal_P_residual_max_abs=float(np.abs(residuals["proposal"]).max()),
            selected_minus_original_stored_energy=trace["states"][-1]["stored_parent_increment_energy"] - trace["states"][0]["stored_parent_increment_energy"],
            selected_minus_original_proposal_energy=trace["states"][-1]["stored_parent_increment_energy"] - float(np.sum(candidate["update"] ** 2) / 2),
            net_stored_correction_P_residual_max_abs=float(np.abs(residuals["net_stored_correction"]).max()),
            observed_corrected_states=len(trace["states"]) - 1,
            selected_commit_file_sha256=committed_sha,
            selected_commit=committed,
            inherited_row_drift_reproduced_by_helper=trace["states"][0]["protection"]["row_max_logit_drift"] == manifest[
                "inherited_observation_used_to_select_this_posthoc_repair"]["protection_row_max_logit_drift"])
        results["head_refinement"] = head_result
        write_json(args.output / "HEAD_REFINEMENT.json", head_result)
        if calls > protocol["resource_limit"]["max_refinement_head_calls_including_parent"]:
            raise RuntimeError("registered head-call budget exceeded")
        # The stored-head phase is finished. Do not retain its two full weight
        # copies while loading the complete model for independent validation.
        del observe, working_head, parent_head, file_head, protected_view, backing, index
        # This phase is downstream of the immutable selection commitment.
        full_model_validation(source, args.model, args.output, protocol, manifest, committed, committed_sha, p,
            helper_logits, parent_head_sha, results["full_model_validation"], np, torch, deadline)
        results["complete"] = True
    except BaseException as error:
        failure, results["error"] = error, repr(error)
    finally:
        integrity_errors = []
        for key, check in [
            ("sources_inputs_unchanged", lambda: digest(source / "SOURCE_FREEZE.json") == freeze_sha and all(
                digest(source / name) == expected for name, expected in freeze["files"].items())),
            ("model_files_unchanged", lambda: all(digest(args.model / name) == expected for name, expected in freeze["model"].items())),
            ("output_size_within_budget", lambda: sum(p.stat().st_size for p in args.output.iterdir() if p.is_file()) <= protocol["resource_limit"]["new_output_bytes"]),
        ]:
            try:
                results[key] = bool(check())
            except Exception as error:
                results[key], results[key + "_error"] = False, repr(error)
            if not results[key]:
                integrity_errors.append(key)
        if time.monotonic() - started > protocol["resource_limit"]["whole_process_seconds"]:
            integrity_errors.append("process_budget_exceeded")
        if failure is not None or integrity_errors:
            results["complete"] = False
            results["full_model_validation"]["repair_confirmed"] = False
        results.update(integrity_errors=integrity_errors, wall_seconds=time.monotonic() - started,
            process_cpu_seconds=time.process_time() - cpu_started, max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        try:
            write_json(args.output / "RESULTS.json", results)
        finally:
            if limits is not None:
                limits.restore_original_limits()
            if np_errors is not None:
                np.seterr(**np_errors)
    if failure is not None:
        raise failure
    if integrity_errors:
        raise RuntimeError("; ".join(integrity_errors))


if __name__ == "__main__":
    main()
